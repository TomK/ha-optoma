"""A fake Optoma projector speaking the Telnet control protocol, for tests."""

import asyncio

PROMPT = b"Optoma_PJ> "

UHD550X_REPLIES = {
    "124": "OK1",
    "121": "OK8",
    "108": "OK04805",
    "122": "OKC008",
    "150": "OK10480508C00803",
    "151": "OK6",
    "353": "OKQ78V7120B01",
    # Set commands answer P (pass), per Optoma's protocol lists.
    "00": "P",
    "02": "P",
    "12": "P",
    "20": "P",
}


# Real UHD550X replies in standby: garbage in the lamp field, lamp query 0, no input or serial.
UHD550X_STANDBY_REPLIES = UHD550X_REPLIES | {
    "124": "OK0",
    "150": "OK01>\xc0\xd9700C00800",
    "108": "OK00000",
    "121": "F",
    "353": "F",
}


class FakeOptoma:
    """Telnet server on localhost that answers commands from `replies`.

    `replies` maps a command code to the reply text; it may hold several lines separated by
    CRLF (to put a notification before a reply). Unknown codes get `F`. Like the real
    projector it serves one session at a time when `single_session` is set: a second client
    connects but receives nothing until the first disconnects.
    """

    def __init__(self, replies: dict[str, str] | None = None, *, single_session: bool = True):
        self.replies = dict(UHD550X_REPLIES if replies is None else replies)
        self.single_session = single_session
        self.silent_codes: set[str] = set()
        self.truncate_codes: set[str] = set()
        self.delay_codes: dict[str, float] = {}
        self.close_after_prompt = False
        self.received: list[tuple[float, bytes]] = []
        self.connections = 0
        self.port = 0
        self._server: asyncio.Server | None = None
        self._active: asyncio.StreamWriter | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._server:
            self._server.close()
            self.drop()
            await self._server.wait_closed()
            self._server = None

    def drop(self) -> None:
        """Close the active session, as a projector losing its network would."""
        if self._active:
            self._active.close()
            self._active = None

    async def push(self, line: str) -> None:
        """Send an unprompted line to the active session."""
        assert self._active, "no active session"
        self._active.write(f"{line}\r\n".encode())
        await self._active.drain()

    @property
    def commands(self) -> list[bytes]:
        return [cmd for _, cmd in self.received]

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self.single_session and self._active is not None:
            await self._hold_busy(reader, writer)
            return
        self._active = writer
        self.connections += 1
        try:
            writer.write(PROMPT)
            await writer.drain()
            if self.close_after_prompt:
                return
            while True:
                raw = await reader.readuntil(b"\r")
                await self._answer(raw, writer)
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            if self._active is writer:
                self._active = None
            writer.close()

    async def _answer(self, raw: bytes, writer: asyncio.StreamWriter) -> None:
        loop = asyncio.get_running_loop()
        self.received.append((loop.time(), raw))
        code = raw.decode().strip()[3:].split(" ")[0]
        if code in self.silent_codes:
            return
        reply = self.replies.get(code, "F")
        if code in self.delay_codes:
            await asyncio.sleep(self.delay_codes[code])
        if code in self.truncate_codes:
            writer.write(reply.encode()[: max(1, len(reply) // 2)])
            await writer.drain()
            writer.close()
            raise ConnectionError("truncated")
        writer.write(reply.encode("latin-1") + b"\r\n" + PROMPT)
        await writer.drain()

    @staticmethod
    async def _hold_busy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while await reader.read(256):
                pass
        except (ConnectionError, OSError):
            pass
        finally:
            writer.close()
