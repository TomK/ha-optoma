"""Tests for the single-session Optoma client against a fake projector."""

import asyncio
import logging

import pytest

from custom_components.optoma.protocol.client import (
    OptomaClient,
    OptomaCommandFailed,
    OptomaConnectionError,
)
from custom_components.optoma.protocol.messages import Notification, PowerState
from custom_components.optoma.protocol.transport import tcp_connector

LOGGER = "custom_components.optoma.protocol.client"


async def until(predicate, timeout: float = 2.0) -> None:
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0.01)


@pytest.fixture
def notes() -> list[Notification]:
    return []


@pytest.fixture
def connection_events() -> list[bool]:
    return []


def make_client(port: int, notes=None, events=None, **kwargs) -> OptomaClient:
    options = {
        "command_timeout": 0.5,
        "prompt_timeout": 0.5,
        "max_backoff": 0.2,
        "spacing": 0.2,
        "outage_grace": 0.0,
    } | kwargs
    return OptomaClient(
        tcp_connector("127.0.0.1", port, timeout=0.5),
        0,
        on_notification=None if notes is None else notes.append,
        on_connection=None if events is None else events.append,
        **options,
    )


@pytest.fixture
async def client(fake, notes, connection_events):
    c = make_client(fake.port, notes, connection_events)
    await c.start()
    await c.wait_connected(2)
    yield c
    await c.stop()


async def test_query_power(client):
    assert await client.query("124") == "1"


async def test_query_sends_encoded_command(fake, client):
    await client.query("124")
    assert fake.commands == [b"~00124 1\r"]


async def test_command_sends_value(fake, client):
    await client.command("00", "1")
    assert fake.commands == [b"~0000 1\r"]


async def test_unsupported_raises(client):
    with pytest.raises(OptomaCommandFailed):
        await client.query("999")


async def test_notification_mid_query(fake, client, notes):
    fake.replies["124"] = "INFO1\r\nOK1"
    assert await client.query("124") == "1"
    assert notes == [Notification(PowerState.WARMING)]


async def test_push_notification(fake, client, notes):
    await fake.push("INFO2")
    await until(lambda: notes == [Notification(PowerState.COOLING)])


async def test_silent_times_out_and_reconnects(fake, client):
    fake.silent_codes = {"124"}
    with pytest.raises(OptomaConnectionError):
        await client.query("124")
    fake.silent_codes = set()
    await until(lambda: fake.connections == 2)
    await client.wait_connected(2)
    assert await client.query("124") == "1"


async def test_truncated_reply(fake, client):
    fake.truncate_codes = {"124"}
    with pytest.raises(OptomaConnectionError):
        await client.query("124")
    fake.truncate_codes = set()
    await until(lambda: fake.connections == 2)
    await client.wait_connected(2)
    assert await client.query("124") == "1"


async def test_drop_then_recover(fake, client, connection_events):
    fake.drop()
    await until(lambda: connection_events == [True, False, True])
    assert client.connected


async def test_command_while_disconnected(fake, client):
    await fake.stop()
    await until(lambda: not client.connected)
    loop = asyncio.get_running_loop()
    started = loop.time()
    with pytest.raises(OptomaConnectionError):
        await client.command("00", "1")
    assert loop.time() - started < 1.0


async def test_busy_session_never_connects(fake):
    _reader, holder = await asyncio.open_connection("127.0.0.1", fake.port)
    await until(lambda: fake.connections == 1)
    c = make_client(fake.port)
    await c.start()
    try:
        with pytest.raises(OptomaConnectionError):
            await c.wait_connected(1)
    finally:
        await c.stop()
        holder.close()


async def test_spacing(fake, client):
    await client.query("124")
    await client.query("121")
    (first, _), (second, _) = fake.received
    assert second - first >= 0.19


async def test_backoff_logs_once(fake, client, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    await fake.stop()
    await asyncio.sleep(1.2)
    warnings = [r for r in caplog.records if r.name == LOGGER and r.levelno == logging.WARNING]
    assert len(warnings) == 1


async def test_recovery_logged_at_info(fake, client, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    fake.drop()
    await until(lambda: fake.connections == 2)
    await client.wait_connected(2)
    infos = [r for r in caplog.records if r.name == LOGGER and r.levelno == logging.INFO]
    assert len(infos) == 1


async def test_stop_is_clean(client):
    await client.stop()
    await client.stop()
    assert not client.connected


async def test_pending_query_fails_on_stop(fake, client):
    fake.silent_codes = {"124"}
    query = asyncio.create_task(client.query("124"))
    await asyncio.sleep(0.05)
    await client.stop()
    with pytest.raises(OptomaConnectionError):
        await query


async def test_stop_is_quiet(client, connection_events, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    await client.stop()
    assert connection_events == [True]
    assert not [r for r in caplog.records if r.name == LOGGER and r.levelno >= logging.WARNING]


async def test_short_drop_is_not_an_outage(fake, notes, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    events: list[bool] = []
    c = make_client(fake.port, notes, events, outage_grace=3.0)
    await c.start()
    try:
        await c.wait_connected(2)
        fake.drop()
        await until(lambda: fake.connections == 2)
        await c.wait_connected(3)
        await asyncio.sleep(0.1)
        assert events == [True]
        assert not [r for r in caplog.records if r.name == LOGGER and r.levelno >= logging.WARNING]
    finally:
        await c.stop()


async def test_long_outage_announced_after_grace(fake, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    events: list[bool] = []
    c = make_client(fake.port, None, events, outage_grace=0.5)
    await c.start()
    try:
        await c.wait_connected(2)
        await fake.stop()
        await asyncio.sleep(0.2)
        assert events == [True]
        await until(lambda: events == [True, False], timeout=2)
        warnings = [r for r in caplog.records if r.name == LOGGER and r.levelno == logging.WARNING]
        assert len(warnings) == 1
    finally:
        await c.stop()


async def test_command_waits_for_reconnect(fake):
    c = make_client(fake.port, outage_grace=3.0, command_timeout=3.0)
    await c.start()
    try:
        await c.wait_connected(2)
        await fake.stop()
        await until(lambda: not c.connected)
        command = asyncio.create_task(c.command("00", "1"))
        await asyncio.sleep(0.3)
        await fake.start()
        await command
        assert fake.commands[-1] == b"~0000 1\r"
    finally:
        await c.stop()


async def test_cancelled_command_does_not_leak_reply(fake, client):
    fake.delay_codes = {"00": 0.4}
    command = asyncio.create_task(client.command("00", "1"))
    await asyncio.sleep(0.1)
    command.cancel()
    with pytest.raises(asyncio.CancelledError):
        await command
    fake.delay_codes = {}
    await client.wait_connected(2)
    assert await client.query("124") == "1"


async def test_slow_reply_within_timeout(fake):
    fake.delay_codes = {"124": 0.6}
    c = make_client(fake.port, command_timeout=1.0)
    await c.start()
    try:
        await c.wait_connected(2)
        assert await c.query("124") == "1"
        assert fake.connections == 1
    finally:
        await c.stop()


async def test_no_tight_loop_when_sessions_drop_at_once(fake):
    fake.close_after_prompt = True
    c = make_client(fake.port, max_backoff=30.0)
    await c.start()
    try:
        await asyncio.sleep(1.5)
        assert fake.connections <= 3
    finally:
        await c.stop()


async def test_raising_callback_does_not_stop_client(fake):
    def explode(_message):
        raise RuntimeError("listener bug")

    c = OptomaClient(
        tcp_connector("127.0.0.1", fake.port, timeout=0.5),
        on_notification=explode,
        command_timeout=0.5,
        outage_grace=0.0,
    )
    await c.start()
    try:
        await c.wait_connected(2)
        await fake.push("INFO1")
        await asyncio.sleep(0.1)
        assert await c.query("124") == "1"
    finally:
        await c.stop()
