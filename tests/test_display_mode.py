"""Tests for the display mode sensor and select."""

from homeassistant.helpers import entity_registry as er

from custom_components.optoma.protocol import models
from tests.fake_optoma import UHD550X_STANDBY_REPLIES

SENSOR = "sensor.optoma_uhd550x_display_mode"
SELECT = "select.optoma_uhd550x_display_mode"


async def test_display_mode_sensor(hass, setup):
    assert hass.states.get(SENSOR).state == "Cinema"


async def test_display_mode_unknown_code(hass, fake, setup):
    fake.replies["150"] = "OK10480508C00877"
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SENSOR).state == "Mode 77"


async def test_display_mode_in_standby(hass, fake, setup):
    fake.replies = dict(UHD550X_STANDBY_REPLIES)
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SENSOR).state == "unknown"


async def test_no_select_without_verified_modes(hass, setup):
    assert hass.states.get(SELECT) is None


async def test_select_when_modes_verified(hass, fake, entry, monkeypatch):
    profile = models.PROFILES["6"]
    verified = models.ModelProfile(
        name=profile.name,
        reported_sources=profile.reported_sources,
        display_modes=profile.display_modes,
        selectable_display_modes={"Cinema": "3", "Bright": "2"},
    )
    monkeypatch.setitem(models.PROFILES, "6", verified)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(SELECT)
    assert state.state == "Cinema"
    assert state.attributes["options"] == ["Cinema", "Bright"]
    assert hass.states.get(SENSOR) is None
    await hass.services.async_call(
        "select", "select_option", {"entity_id": SELECT, "option": "Bright"}, blocking=True
    )
    assert b"~0020 2\r" in fake.commands


async def test_display_mode_unique_id(hass, setup):
    assert er.async_get(hass).async_get(SENSOR).unique_id == "Q78V7120B01_display_mode"
