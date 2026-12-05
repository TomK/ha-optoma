"""Alert events announced by an Optoma projector."""

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OptomaConfigEntry, OptomaCoordinator
from .entity import OptomaEntity
from .protocol import ALERT_TYPES, Alert, alert_type

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OptomaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the projector's alert event entity."""
    async_add_entities([AlertEvent(entry.runtime_data)])


class AlertEvent(OptomaEntity, EventEntity):
    """Faults and warnings such as over-temperature, fan lock or lamp failure."""

    _attr_translation_key = "alert"
    _attr_event_types = ALERT_TYPES

    def __init__(self, coordinator: OptomaCoordinator) -> None:
        super().__init__(coordinator, "alert")

    async def async_added_to_hass(self) -> None:
        """Listen for alerts."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_add_alert_listener(self._handle_alert))

    @callback
    def _handle_alert(self, alert: Alert) -> None:
        self._trigger_event(alert_type(alert.code), {"code": alert.code})
        self.async_write_ha_state()
