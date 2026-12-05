"""Display mode select for Optoma projectors with verified display mode codes."""

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OptomaConfigEntry, OptomaCoordinator
from .entity import OptomaEntity
from .protocol import DISPLAY_MODE_SET, OptomaError

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OptomaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the display mode select when the model's codes are known."""
    coordinator = entry.runtime_data
    if coordinator.identity.profile.selectable_display_modes:
        async_add_entities([DisplayModeSelect(coordinator)])


class DisplayModeSelect(OptomaEntity, SelectEntity):
    """Picture preset."""

    _attr_translation_key = "display_mode"

    def __init__(self, coordinator: OptomaCoordinator) -> None:
        super().__init__(coordinator, "display_mode")
        self._modes = coordinator.identity.profile.selectable_display_modes
        self._attr_options = list(self._modes)

    @property
    def current_option(self) -> str | None:
        """Current display mode, if it's one of the selectable ones."""
        code = self.coordinator.data.display_mode
        label = None if code is None else self.coordinator.identity.profile.display_mode_label(code)
        return label if label in self._modes else None

    async def async_select_option(self, option: str) -> None:
        """Switch display mode."""
        try:
            await self.coordinator.client.command(DISPLAY_MODE_SET, self._modes[option])
        except OptomaError as err:
            raise HomeAssistantError(f"Projector command failed: {err}") from err
        await self.coordinator.async_request_refresh()
