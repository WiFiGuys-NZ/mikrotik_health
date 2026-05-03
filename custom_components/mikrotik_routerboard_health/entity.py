"""Shared entity helpers for MikroTik RouterBOARD Health."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import MikroTikHealthCoordinator


class MikroTikEntity(CoordinatorEntity[MikroTikHealthCoordinator]):
    """Base entity for MikroTik RouterBOARD Health."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: MikroTikHealthCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device registry information."""
        info = self.coordinator.device_info
        if info is None:
            return DeviceInfo(identifiers={(DOMAIN, self.coordinator.entry.entry_id)})

        configuration_url = f"{'https' if self.coordinator.entry.data.get('api_ssl') else 'http'}://{self.coordinator.entry.data['host']}"
        return DeviceInfo(
            identifiers={(DOMAIN, info.stable_id)},
            connections={("mac", info.mac_address)} if info.mac_address else set(),
            manufacturer=MANUFACTURER,
            name=info.identity,
            model=info.model or info.board_name,
            serial_number=info.serial_number,
            sw_version=info.routeros_version,
            hw_version=info.firmware_version,
            configuration_url=configuration_url,
        )
