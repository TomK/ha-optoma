"""Shared fixtures."""

import pytest

from tests.fake_optoma import FakeOptoma


@pytest.fixture
async def fake(socket_enabled):
    """A fake UHD550X on localhost; the HA test plugin blocks sockets unless enabled."""
    server = FakeOptoma()
    await server.start()
    yield server
    await server.stop()
