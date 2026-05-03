"""Binary sensor platform for MikroTik RouterBOARD Health."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import MikroTikHealthCoordinator
from .entity import MikroTikEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    """Set up MikroTik binary sensors."""
    coordinator: MikroTikHealthCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([MikroTikOnlineBinarySensor(coordinator)])


class MikroTikOnlineBinarySensor(MikroTikEntity, BinarySensorEntity):
    """Device online binary sensor."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_has_entity_name = True
    _attr_name = "Online"
    _attr_translation_key = "online"

    def __init__(self, coordinator: MikroTikHealthCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        stable_id = coordinator.device_info.stable_id if coordinator.device_info else coordinator.entry.entry_id
        self._attr_unique_id = f"{stable_id}_online"

    @property
    def is_on(self) -> bool:
        """Return true if the device is online."""
        return bool(self.coordinator.data and self.coordinator.data.get("online"))
