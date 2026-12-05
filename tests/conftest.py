"""Shared fixtures."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.optoma.const import DOMAIN
from tests.fake_optoma import FakeOptoma

SERIAL = "Q78V7120B01"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    return


@pytest.fixture(autouse=True)
def short_timeouts(monkeypatch):
    """Keep connection timeouts short so unreachable-projector tests finish quickly."""
    monkeypatch.setattr("custom_components.optoma.CONNECT_TIMEOUT", 1.0)
    monkeypatch.setattr("custom_components.optoma.config_flow.PROBE_TIMEOUT", 1.0)
    monkeypatch.setattr("custom_components.optoma.coordinator.OUTAGE_GRACE", 0.5)
    monkeypatch.setattr("custom_components.optoma.coordinator.COMMAND_TIMEOUT", 0.5)
    monkeypatch.setattr("custom_components.optoma.coordinator.STALE_AFTER", 60.0)


@pytest.fixture
async def fake(socket_enabled):
    """A fake UHD550X on localhost; the HA test plugin blocks sockets unless enabled."""
    server = FakeOptoma()
    await server.start()
    yield server
    await server.stop()


@pytest.fixture
def entry(hass, fake) -> MockConfigEntry:
    """A config entry pointing at the fake projector, not yet set up."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Optoma UHD550X",
        unique_id=SERIAL,
        data={"host": "127.0.0.1", "port": fake.port, "projector_id": 0},
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
async def setup(hass, entry) -> MockConfigEntry:
    """The config entry, set up."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
