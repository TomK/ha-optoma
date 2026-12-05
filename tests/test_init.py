"""Tests for entry setup, the coordinator and power-state merging."""

import asyncio

from homeassistant.config_entries import ConfigEntryState

from custom_components.optoma.protocol import PowerState
from tests.fake_optoma import UHD550X_STANDBY_REPLIES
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


async def test_standby_keeps_lamp_hours(hass, fake, setup):
    coordinator = setup.runtime_data
    fake.replies = dict(UHD550X_STANDBY_REPLIES)
    await coordinator.async_refresh()
    assert coordinator.data.power is PowerState.STANDBY
    assert coordinator.data.source is None
    assert coordinator.data.lamp_hours == 4805


async def test_setup_in_standby(hass, fake, entry):
    fake.replies = dict(UHD550X_STANDBY_REPLIES)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.data.power is PowerState.STANDBY
    assert coordinator.data.lamp_hours is None
    assert coordinator.identity.serial is None
    assert coordinator.identity.profile.name == "UHD550X"


async def test_lamp_hours_after_standby_start(hass, fake, entry):
    fake.replies = dict(UHD550X_STANDBY_REPLIES)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    fake.replies["124"] = "OK1"
    fake.replies["150"] = "OK10480908C00803"
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.data.lamp_hours == 4809


async def test_generic_model_without_info_query(hass, fake, entry):
    del fake.replies["150"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    data = entry.runtime_data.data
    assert data.source == 8
    assert data.lamp_hours == 4805


async def test_outage_marks_update_failed(hass, fake, setup):
    coordinator = setup.runtime_data
    await fake.stop()
    await until(lambda: not coordinator.last_update_success)
    await fake.start()
    await until(lambda: coordinator.last_update_success, timeout=5)


async def test_brief_drop_keeps_last_data(hass, fake, setup):
    coordinator = setup.runtime_data
    fake.drop()
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data.power is PowerState.ON


async def test_unexpected_power_reply_is_not_standby(hass, fake, setup):
    coordinator = setup.runtime_data
    fake.replies["124"] = "OK"
    await coordinator.async_refresh()
    assert coordinator.data.power is PowerState.ON


async def test_unexpected_power_reply_at_setup_retries(hass, fake, entry):
    fake.replies["124"] = "OK7"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_stale_data_expires(hass, fake, setup, monkeypatch):
    monkeypatch.setattr("custom_components.optoma.coordinator.STALE_AFTER", 0.2)
    coordinator = setup.runtime_data
    fake.replies["124"] = "OK"
    await asyncio.sleep(0.3)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success


async def test_ha_client_uses_command_timeout(hass, setup):
    assert setup.runtime_data.client._command_timeout == 0.5
