"""Tests for the projector alert event entity."""

from tests.protocol.test_client import until

EVENT = "event.optoma_uhd550x_alert"


async def test_alert_entity_exists(hass, setup):
    assert hass.states.get(EVENT) is not None


async def test_over_temperature_alert(hass, fake, setup):
    await fake.push("INFO7")
    await until(lambda: hass.states.get(EVENT).attributes.get("event_type") == "over_temperature")
    assert hass.states.get(EVENT).attributes["code"] == 7


async def test_unknown_alert_is_other(hass, fake, setup):
    await fake.push("INFO42")
    await until(lambda: hass.states.get(EVENT).attributes.get("event_type") == "other")
    assert hass.states.get(EVENT).attributes["code"] == 42


async def test_power_announcements_are_not_alerts(hass, fake, setup):
    before = hass.states.get(EVENT).state
    await fake.push("INFO1")
    await until(lambda: hass.states.get("sensor.optoma_uhd550x_power_status").state == "warming")
    assert hass.states.get(EVENT).state == before
