"""Media player for an Optoma projector."""

from collections.abc import Awaitable

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OptomaConfigEntry
from .entity import OptomaEntity
from .protocol import INPUT_SET, POWER_SET, OptomaError, PowerState

PARALLEL_UPDATES = 1

# Warming up counts as on and cooling down as off, so automations see one change per switch.
_STATE = {
    PowerState.ON: MediaPlayerState.ON,
    PowerState.WARMING: MediaPlayerState.ON,
    PowerState.STANDBY: MediaPlayerState.OFF,
    PowerState.COOLING: MediaPlayerState.OFF,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OptomaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the projector's media player."""
    async_add_entities([OptomaMediaPlayer(entry.runtime_data)])


class OptomaMediaPlayer(OptomaEntity, MediaPlayerEntity):
    """Power and source control for the projector."""

    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.PROJECTOR

    @property
    def _selectable(self) -> dict[str, str]:
        return self.coordinator.identity.profile.selectable_sources

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Source selection only when the model's input codes are known."""
        features = MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF
        if self._selectable:
            features |= MediaPlayerEntityFeature.SELECT_SOURCE
        return features

    @property
    def state(self) -> MediaPlayerState | None:
        """On or off."""
        power = self.coordinator.data.power
        return None if power is None else _STATE[power]

    @property
    def available(self) -> bool:
        """Unavailable while the power state is unknown."""
        return super().available and self.coordinator.data.power is not None

    @property
    def source(self) -> str | None:
        """The input with a signal, if any."""
        code = self.coordinator.data.source
        return None if code is None else self.coordinator.identity.profile.source_label(code)

    @property
    def source_list(self) -> list[str] | None:
        """Inputs that can be selected."""
        return list(self._selectable) or None

    async def async_turn_on(self) -> None:
        """Turn the projector on."""
        await self._send(self.coordinator.client.command(POWER_SET, "1"))

    async def async_turn_off(self) -> None:
        """Turn the projector off; it cools down by itself."""
        await self._send(self.coordinator.client.command(POWER_SET, "0"))

    async def async_select_source(self, source: str) -> None:
        """Switch input."""
        if source not in self._selectable:
            raise HomeAssistantError(f"Unknown source {source!r}")
        await self._send(self.coordinator.client.command(INPUT_SET, self._selectable[source]))

    async def _send(self, command: Awaitable[None]) -> None:
        try:
            await command
        except OptomaError as err:
            raise HomeAssistantError(f"Projector command failed: {err}") from err
        await self.coordinator.async_request_refresh()
