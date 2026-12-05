"""The Optoma projector integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .coordinator import OptomaConfigEntry, OptomaCoordinator, async_identify
from .protocol import OptomaError

PLATFORMS = [Platform.EVENT, Platform.MEDIA_PLAYER, Platform.SELECT, Platform.SENSOR]

# Seconds to wait for the projector's prompt at setup before retrying later.
CONNECT_TIMEOUT = 10.0


async def async_setup_entry(hass: HomeAssistant, entry: OptomaConfigEntry) -> bool:
    """Connect to the projector and set up its entities."""
    coordinator = OptomaCoordinator(hass, entry)
    client = coordinator.client
    await client.start()
    try:
        await client.wait_connected(CONNECT_TIMEOUT)
        coordinator.identity = await async_identify(client)
    except OptomaError as err:
        await client.stop()
        raise ConfigEntryNotReady(f"Cannot reach the projector: {err}") from err
    entry.async_on_unload(client.stop)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: OptomaConfigEntry) -> bool:
    """Unload the entities; the client stops through async_on_unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
