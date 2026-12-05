"""Tests for the power status and lamp hours sensors."""

from homeassistant.helpers import entity_registry as er

from tests.protocol.test_client import until

POWER = "sensor.optoma_uhd550x_power_status"
LAMP = "sensor.optoma_uhd550x_lamp_hours"


async def test_power_status_on(hass, setup):
    assert hass.states.get(POWER).state == "on"


async def test_power_status_options(hass, setup):
    assert hass.states.get(POWER).attributes["options"] == ["standby", "warming", "on", "cooling"]


async def test_power_status_follows_notification(hass, fake, setup):
    await fake.push("INFO2")
    await until(lambda: hass.states.get(POWER).state == "cooling")


async def test_lamp_hours(hass, setup):
    lamp = hass.states.get(LAMP)
    assert lamp.state == "4805"
    assert lamp.attributes["unit_of_measurement"] == "h"
    assert lamp.attributes["state_class"] == "total_increasing"


async def test_lamp_hours_is_diagnostic(hass, setup):
    assert er.async_get(hass).async_get(LAMP).entity_category == "diagnostic"


async def test_unique_ids(hass, setup):
    registry = er.async_get(hass)
    assert registry.async_get(POWER).unique_id == "Q78V7120B01_power_status"
    assert registry.async_get(LAMP).unique_id == "Q78V7120B01_lamp_hours"
    assert registry.async_get("media_player.optoma_uhd550x").unique_id == "Q78V7120B01"
