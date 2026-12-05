"""Tests for the projector media player."""

import asyncio

import pytest

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.exceptions import HomeAssistantError

from tests.protocol.test_client import until

ENTITY = "media_player.optoma_uhd550x"


def state(hass):
    return hass.states.get(ENTITY)


async def test_on_with_hdmi2(hass, setup):
    assert state(hass).state == "on"
    assert state(hass).attributes["source"] == "HDMI 2/MHL"


async def test_device_class_projector(hass, setup):
    assert state(hass).attributes["device_class"] == "projector"


async def test_standby_is_off(hass, fake, setup):
    fake.replies["124"] = "OK0"
    fake.replies["150"] = "OK00480500C00800"
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass).state == "off"


async def test_cooling_is_off(hass, fake, setup):
    await fake.push("INFO2")
    await until(lambda: state(hass).state == "off")


async def test_warming_is_on(hass, fake, setup):
    fake.replies["124"] = "OK0"
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    await fake.push("INFO1")
    await until(lambda: state(hass).state == "on")


async def test_no_signal_source_none(hass, fake, setup):
    fake.replies["150"] = "OK10480500C00800"
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert "source" not in state(hass).attributes


async def test_unknown_source_label(hass, fake, setup):
    fake.replies["150"] = "OK10480505C00803"
    await setup.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state(hass).attributes["source"] == "Input 5"


async def test_no_select_source_without_verified_inputs(hass, setup):
    features = state(hass).attributes["supported_features"]
    assert not features & MediaPlayerEntityFeature.SELECT_SOURCE
    assert features & MediaPlayerEntityFeature.TURN_ON
    assert features & MediaPlayerEntityFeature.TURN_OFF


async def test_turn_on_sends_power_command(hass, fake, setup):
    await hass.services.async_call("media_player", "turn_on", {"entity_id": ENTITY}, blocking=True)
    assert b"~0000 1\r" in fake.commands


async def test_turn_off_sends_power_command(hass, fake, setup):
    await hass.services.async_call("media_player", "turn_off", {"entity_id": ENTITY}, blocking=True)
    assert b"~0000 0\r" in fake.commands


async def test_rejected_command_raises(hass, fake, setup):
    fake.replies["00"] = "F"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "media_player", "turn_off", {"entity_id": ENTITY}, blocking=True
        )


async def test_unavailable_on_outage(hass, fake, setup):
    await fake.stop()
    await until(lambda: state(hass).state == "unavailable")
    await fake.start()
    await until(lambda: state(hass).state == "on", timeout=5)


async def test_brief_drop_stays_on(hass, fake, setup):
    changes = []
    hass.bus.async_listen(
        "state_changed", lambda event: changes.append(event.data["new_state"].state)
    )
    fake.drop()
    await until(lambda: fake.connections == 2)
    await until(lambda: setup.runtime_data.client.connected)
    await asyncio.sleep(0.6)
    assert "unavailable" not in changes
    assert state(hass).state == "on"


async def test_turn_off_when_disconnected_raises(hass, fake, setup):
    coordinator = setup.runtime_data
    await fake.stop()
    await until(lambda: not coordinator.client.connected)
    entity = hass.data["entity_components"]["media_player"].get_entity(ENTITY)
    with pytest.raises(HomeAssistantError):
        await entity.async_turn_off()
