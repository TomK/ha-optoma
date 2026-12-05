"""Single-session client for the Optoma control protocol."""

import asyncio
from collections.abc import Callable
import contextlib
import logging

from .framing import PROMPT, LineSplitter
from .messages import Alert, Notification, Reply, classify, encode
from .transport import Connector

_LOGGER = logging.getLogger(__name__)


class OptomaError(Exception):
    """Base error for the Optoma client."""


class OptomaConnectionError(OptomaError):
    """The projector isn't connected, or stopped answering."""


class OptomaCommandFailed(OptomaError):
    """The projector rejected a command (`F`)."""


class OptomaClient:
    """Holds one session to the projector and serialises commands over it.

    The projector serves a single session, answers commands without saying which command a
    reply belongs to, and may announce power changes at any time. The client keeps one command
    in flight, routes announcements to `on_notification`, and reconnects with backoff whenever
    the session drops, a read times out or the prompt never arrives.

    Some projectors reset the session every few minutes. A drop that reconnects within
    `outage_grace` seconds isn't reported: `available` stays true, `on_connection` isn't called
    and commands wait for the new session.
    """

    def __init__(
        self,
        connector: Connector,
        projector_id: int = 0,
        *,
        on_notification: Callable[[Notification | Alert], None] | None = None,
        on_connection: Callable[[bool], None] | None = None,
        command_timeout: float = 2.0,
        spacing: float = 0.2,
        prompt_timeout: float = 5.0,
        max_backoff: float = 30.0,
        outage_grace: float = 30.0,
        healthy_session: float = 5.0,
    ) -> None:
        self._connector = connector
        self._projector_id = projector_id
        self._on_notification = on_notification
        self._on_connection = on_connection
        self._command_timeout = command_timeout
        self._spacing = spacing
        self._prompt_timeout = prompt_timeout
        self._max_backoff = max_backoff
        self._outage_grace = outage_grace
        self._healthy_session = healthy_session

        self._task: asyncio.Task[None] | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._connected = asyncio.Event()
        self._lock = asyncio.Lock()
        self._pending: asyncio.Future[Reply] | None = None
        self._last_request_end = 0.0
        self._outage_logged = False
        self._grace_handle: asyncio.TimerHandle | None = None

    @property
    def connected(self) -> bool:
        """Whether a session is open and ready for commands."""
        return self._connected.is_set()

    @property
    def available(self) -> bool:
        """Connected, or reconnecting within the grace period."""
        return self.connected or self._grace_handle is not None

    async def start(self) -> None:
        """Start connecting in the background."""
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="optoma-client")

    async def stop(self) -> None:
        """Close the session and stop reconnecting."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._close("client stopped", announce=False)
        self._cancel_grace()

    async def wait_connected(self, timeout: float) -> None:
        """Wait until a session is open."""
        try:
            async with asyncio.timeout(timeout):
                await self._connected.wait()
        except TimeoutError as err:
            raise OptomaConnectionError("projector did not connect") from err

    async def query(self, code: str) -> str:
        """Send a query and return the reply data."""
        return await self._request(code, "1")

    async def command(self, code: str, value: str) -> None:
        """Send a command."""
        await self._request(code, value)

    async def _request(self, code: str, value: str) -> str:
        data = encode(self._projector_id, code, value)
        loop = asyncio.get_running_loop()
        async with self._lock:
            if not self.connected:
                await self.wait_connected(self._command_timeout)
            await asyncio.sleep(max(0.0, self._last_request_end + self._spacing - loop.time()))
            if not self.connected or self._writer is None:
                raise OptomaConnectionError("projector not connected")
            self._pending = loop.create_future()
            try:
                self._writer.write(data)
                async with asyncio.timeout(self._command_timeout):
                    await self._writer.drain()
                    reply = await self._pending
            except TimeoutError as err:
                # A projector that stops answering mid-session gets a fresh session.
                self._close(f"no reply to {code}")
                raise OptomaConnectionError(f"no reply to {code}") from err
            except (ConnectionError, OSError) as err:
                self._close(f"send failed: {err!r}")
                raise OptomaConnectionError(f"send failed: {err!r}") from err
            except asyncio.CancelledError:
                # The reply may still arrive; a fresh session keeps it from answering the next command.
                self._close("request cancelled")
                raise
            finally:
                self._pending = None
                self._last_request_end = loop.time()
        if not reply.ok:
            raise OptomaCommandFailed(f"projector rejected {code} {value}")
        return reply.data

    async def _run(self) -> None:
        loop = asyncio.get_running_loop()
        delay = 0.0
        while True:
            try:
                reader, writer = await self._connector()
            except (TimeoutError, OSError) as err:
                self._log_outage(f"cannot connect: {err!r}")
            else:
                try:
                    splitter = LineSplitter()
                    leftover = await self._await_prompt(reader)
                    self._writer = writer
                    session_start = loop.time()
                    self._set_connected()
                    self._dispatch(splitter.feed(leftover))
                    while chunk := await reader.read(1024):
                        self._dispatch(splitter.feed(chunk))
                    self._close("projector closed the session")
                    if loop.time() - session_start >= self._healthy_session:
                        delay = 0.0  # a session that lasted gets an immediate retry
                except (TimeoutError, OSError, asyncio.IncompleteReadError) as err:
                    if self._writer is writer and loop.time() - session_start >= self._healthy_session:
                        delay = 0.0
                    self._close(f"session failed: {err!r}")
                finally:
                    writer.close()
            await asyncio.sleep(delay)
            delay = min(max(delay * 2, 1.0), self._max_backoff)

    async def _await_prompt(self, reader: asyncio.StreamReader) -> bytes:
        """Read until the prompt; return whatever followed it."""
        buffer = b""
        async with asyncio.timeout(self._prompt_timeout):
            while PROMPT not in buffer:
                chunk = await reader.read(256)
                if not chunk:
                    raise ConnectionResetError("closed before the prompt")
                buffer += chunk
        return buffer.split(PROMPT, 1)[1]

    def _dispatch(self, lines: list[str]) -> None:
        for line in lines:
            message = classify(line)
            if isinstance(message, (Notification, Alert)):
                if self._on_notification:
                    try:
                        self._on_notification(message)
                    except Exception:
                        # A listener bug must not stop the session's read loop.
                        _LOGGER.exception("Error handling projector announcement %r", line)
            elif isinstance(message, Reply):
                if self._pending is not None and not self._pending.done():
                    self._pending.set_result(message)
            else:
                _LOGGER.debug("Ignoring line from projector: %r", line)

    def _set_connected(self) -> None:
        self._connected.set()
        if self._grace_handle is not None:
            self._cancel_grace()
            _LOGGER.debug("Optoma projector session re-established")
            return
        if self._outage_logged:
            _LOGGER.info("Optoma projector connection restored")
            self._outage_logged = False
        if self._on_connection:
            self._on_connection(True)

    def _close(self, reason: str, *, announce: bool = True) -> None:
        """Drop the session (if any) and fail the pending request.

        `announce` starts the outage grace period (or reports the outage at once when there's
        no grace period); a deliberate stop does neither.
        """
        if self._writer is not None:
            self._writer.close()
            self._writer = None
        if self._pending is not None and not self._pending.done():
            self._pending.set_exception(OptomaConnectionError(reason))
        if not self.connected:
            return
        self._connected.clear()
        if not announce:
            return
        if self._outage_grace > 0:
            _LOGGER.debug("Optoma projector session dropped (%s); reconnecting", reason)
            self._grace_handle = asyncio.get_running_loop().call_later(
                self._outage_grace, self._announce_outage, reason
            )
        else:
            self._announce_outage(reason)

    def _announce_outage(self, reason: str) -> None:
        self._grace_handle = None
        self._log_outage(reason)
        if self._on_connection:
            self._on_connection(False)

    def _cancel_grace(self) -> None:
        if self._grace_handle is not None:
            self._grace_handle.cancel()
            self._grace_handle = None

    def _log_outage(self, reason: str) -> None:
        if self._grace_handle is not None:
            _LOGGER.debug("Optoma projector reconnect failed within grace period: %s", reason)
        elif self._outage_logged:
            _LOGGER.debug("Optoma projector still unavailable: %s", reason)
        else:
            _LOGGER.warning("Optoma projector unavailable: %s", reason)
            self._outage_logged = True
