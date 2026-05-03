"""Diagnostics for MikroTik RouterBOARD Health."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_SNMP_COMMUNITY, DOMAIN

TO_REDACT = {"password", CONF_SNMP_COMMUNITY}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = hass.data[DOMAIN].get(entry.entry_id)
    device_info = coordinator.device_info if coordinator else None
    discovered = coordinator.discovered_sensors if coordinator else []

    return {
        "entry": async_redact_data(
            {
                "data": dict(entry.data),
                "options": dict(entry.options),
                "title": entry.title,
            },
            TO_REDACT,
        ),
        "device": {
            "identity": getattr(device_info, "identity", None),
            "model": getattr(device_info, "model", None),
            "serial_number_present": bool(getattr(device_info, "serial_number", None)),
            "mac_address_present": bool(getattr(device_info, "mac_address", None)),
            "routeros_version": getattr(device_info, "routeros_version", None),
            "firmware_version": getattr(device_info, "firmware_version", None),
        },
        "discovered_sensors": [
            {
                "key": sensor.description.key,
                "name": sensor.description.name,
                "group": sensor.description.group,
                "oid": sensor.description.oid,
                "source": sensor.description.source,
                "discovery_method": sensor.description.discovery_method,
            }
            for sensor in discovered
        ],
    }
