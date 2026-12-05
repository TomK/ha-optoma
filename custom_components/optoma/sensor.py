"""Sensors for an Optoma projector."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import OptomaConfigEntry, OptomaCoordinator
from .entity import OptomaEntity
from .protocol import PowerState

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OptomaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the projector's sensors."""
    coordinator = entry.runtime_data
    async_add_entities([PowerStatusSensor(coordinator), LampHoursSensor(coordinator)])


class PowerStatusSensor(OptomaEntity, SensorEntity):
    """Standby, warming up, on or cooling down."""

    _attr_translation_key = "power_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [state.value for state in PowerState]

    def __init__(self, coordinator: OptomaCoordinator) -> None:
        super().__init__(coordinator, "power_status")

    @property
    def native_value(self) -> str | None:
        """Current power state."""
        power = self.coordinator.data.power
        return None if power is None else power.value


class LampHoursSensor(OptomaEntity, SensorEntity):
    """Hours the lamp has run."""

    _attr_translation_key = "lamp_hours"
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: OptomaCoordinator) -> None:
        super().__init__(coordinator, "lamp_hours")

    @property
    def native_value(self) -> int | None:
        """Lamp hours."""
        return self.coordinator.data.lamp_hours
