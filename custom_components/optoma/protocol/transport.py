"""Connection factories for the Optoma client."""

import asyncio
from collections.abc import Awaitable, Callable

type Connector = Callable[[], Awaitable[tuple[asyncio.StreamReader, asyncio.StreamWriter]]]


def tcp_connector(host: str, port: int, timeout: float = 5.0) -> Connector:
    """Connector for the projector's Telnet port (or a serial-to-TCP bridge)."""

    async def connect() -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        async with asyncio.timeout(timeout):
            return await asyncio.open_connection(host, port)

    return connect
