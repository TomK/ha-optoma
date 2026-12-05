"""Tests for entry setup, the coordinator and power-state merging."""

from homeassistant.config_entries import ConfigEntryState

from custom_components.optoma.protocol import PowerState
from tests.protocol.test_client import until


async def test_setup_and_unload(hass, setup):
    assert setup.state is ConfigEntryState.LOADED
    client = setup.runtime_data.client
    assert client.connected
    assert await hass.config_entries.async_unload(setup.entry_id)
    assert not client.connected


async def test_initial_data(hass, setup):
    data = setup.runtime_data.data
    assert data.power is PowerState.ON
    assert data.source == 8
    assert data.lamp_hours == 4805


async def test_identity(hass, setup):
    coordinator = setup.runtime_data
    assert coordinator.identity.profile.name == "UHD550X"
    assert coordinator.identity.firmware == "C008"
    assert coordinator.identity.serial == "Q78V7120B01"


async def test_setup_retry_when_unreachable(hass, fake, entry):
    await fake.stop()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_notification_updates_immediately(hass, fake, setup):
    coordinator = setup.runtime_data
    await fake.push("INFO2")
    await until(lambda: coordinator.data.power is PowerState.COOLING)


async def test_warming_notification_survives_poll(hass, fake, setup):
    coordinator = setup.runtime_data
    await fake.push("INFO1")
    await until(lambda: coordinator.data.power is PowerState.WARMING)
    await coordinator.async_refresh()
    assert coordinator.data.power is PowerState.WARMING


async def test_poll_overrides_contradicting_notification(hass, fake, setup):
    coordinator = setup.runtime_data
    await fake.push("INFO2")
    await until(lambda: coordinator.data.power is PowerState.COOLING)
    await coordinator.async_refresh()  # projector still reports on
    assert coordinator.data.power is PowerState.ON


async def test_standby_poll(hass, fake, setup):
    coordinator = setup.runtime_data
    fake.replies["124"] = "OK0"
    fake.replies["150"] = "OK00480500C00800"
    await coordinator.async_refresh()
    assert coordinator.data.power is PowerState.STANDBY
    assert coordinator.data.source == 0


async def test_generic_model_without_info_query(hass, fake, entry):
    del fake.replies["150"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    data = entry.runtime_data.data
    assert data.source == 8
    assert data.lamp_hours == 4805


async def test_disconnect_marks_update_failed(hass, fake, setup):
    coordinator = setup.runtime_data
    fake.drop()
    await until(lambda: not coordinator.last_update_success)
    await until(lambda: coordinator.last_update_success, timeout=5)
