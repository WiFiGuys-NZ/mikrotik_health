"""Sensor platform for MikroTik RouterBOARD Health."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_DISCOVERY_METHOD, ATTR_OID, ATTR_RAW_VALUE, ATTR_SOURCE, DOMAIN, SensorDescription
from .coordinator import MikroTikHealthCoordinator
from .entity import MikroTikEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    """Set up MikroTik sensors."""
    coordinator: MikroTikHealthCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        MikroTikHealthSensor(coordinator, sensor.description)
        for sensor in coordinator.discovered_sensors
    )


class MikroTikHealthSensor(MikroTikEntity, SensorEntity):
    """Representation of a MikroTik health sensor."""

    def __init__(self, coordinator: MikroTikHealthCoordinator, description: SensorDescription) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        stable_id = coordinator.device_info.stable_id if coordinator.device_info else coordinator.entry.entry_id
        self._attr_unique_id = f"{stable_id}_{description.key}"
        self._attr_translation_key = description.key
        self._attr_name = description.name
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class
        self._attr_native_unit_of_measurement = description.native_unit_of_measurement
        self._attr_suggested_display_precision = description.suggested_display_precision
        self._attr_icon = description.icon
        if description.entity_category:
            self._attr_entity_category = EntityCategory(description.entity_category)

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        return self.coordinator.data.get(self.entity_description.key) if self.coordinator.data else None

    @property
    def available(self) -> bool:
        """Return entity availability."""
        if self.entity_description.source == "api":
            return self.native_value is not None
        return bool(self.coordinator.data and self.coordinator.data.get("online") and self.native_value is not None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return useful debug attributes."""
        raw = self.coordinator.data.get("_raw", {}) if self.coordinator.data else {}
        attrs: dict[str, Any] = {
            ATTR_SOURCE: self.entity_description.source,
            ATTR_DISCOVERY_METHOD: self.entity_description.discovery_method,
        }
        if self.entity_description.oid:
            attrs[ATTR_OID] = self.entity_description.oid
        if self.entity_description.key in raw:
            attrs[ATTR_RAW_VALUE] = raw[self.entity_description.key]
        return attrs
