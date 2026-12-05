"""Base entity for the Optoma integration."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import OptomaCoordinator


class OptomaEntity(CoordinatorEntity[OptomaCoordinator]):
    """An entity of one projector."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: OptomaCoordinator, key: str | None = None) -> None:
        super().__init__(coordinator)
        device_id = coordinator.config_entry.unique_id or coordinator.config_entry.entry_id
        self._attr_unique_id = device_id if key is None else f"{device_id}_{key}"
        identity = coordinator.identity
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=coordinator.config_entry.title,
            manufacturer="Optoma",
            model=identity.profile.name,
            serial_number=identity.serial,
            sw_version=identity.firmware,
        )

    @property
    def available(self) -> bool:
        """Available while the session is up (or briefly reconnecting) and updates work."""
        return super().available and self.coordinator.client.available
