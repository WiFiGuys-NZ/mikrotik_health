"""Health sensor discovery for MikroTik RouterBOARD devices."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import re
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

from .api import RouterBoardInfo
from .const import (
    HEALTH_NAME_MAP,
    KNOWN_HEALTH_OIDS,
    SYSTEM_SENSOR_DESCRIPTIONS,
    SensorDescription,
    SensorGroup,
)
from .snmp import SnmpClient, SnmpValue

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DiscoveredSensor:
    """A health sensor discovered on a MikroTik device."""

    description: SensorDescription
    initial_value: Any | None = None
    raw_value: str | None = None


async def async_discover_sensors(
    device_info: RouterBoardInfo,
    snmp_client: SnmpClient,
    enabled_groups: list[str],
) -> list[DiscoveredSensor]:
    """Discover available sensors from RouterOS API and verified SNMP OIDs."""
    enabled = {SensorGroup(group) for group in enabled_groups}
    discovered: dict[str, DiscoveredSensor] = {}

    for sensor in _api_oid_sensors(device_info):
        if sensor.description.group in enabled:
            value = await _verify_snmp_sensor(snmp_client, sensor.description)
            if value:
                discovered[sensor.description.key] = DiscoveredSensor(
                    description=sensor.description,
                    initial_value=_scale_value(value.value, sensor.description),
                    raw_value=value.raw_value,
                )

    for description in KNOWN_HEALTH_OIDS:
        if description.group not in enabled or description.key in discovered:
            continue
        value = await _verify_snmp_sensor(snmp_client, description)
        if value:
            discovered[description.key] = DiscoveredSensor(
                description=description,
                initial_value=_scale_value(value.value, description),
                raw_value=value.raw_value,
            )

    if SensorGroup.SYSTEM in enabled:
        for description in SYSTEM_SENSOR_DESCRIPTIONS:
            discovered.setdefault(description.key, DiscoveredSensor(description=description))

    return list(discovered.values())


def _api_oid_sensors(device_info: RouterBoardInfo) -> list[DiscoveredSensor]:
    """Build sensor descriptions from `/system health print oid` rows."""
    sensors: list[DiscoveredSensor] = []
    oid_rows = device_info.health_oid_rows or []
    health_rows = device_info.health_rows or []
    health_by_name = {_normalize_key(str(row.get("name", ""))): row for row in health_rows if row.get("name")}

    for row in oid_rows:
        name = _extract_name(row)
        oid = _extract_oid(row)
        if not name or not oid:
            continue

        normalized = _normalize_key(name)
        metadata = _metadata_for_name(normalized)
        group = metadata.get("group", SensorGroup.SYSTEM)
        row_value = health_by_name.get(normalized, {}).get("value")
        sensor = SensorDescription(
            key=normalized,
            name=_friendly_name(name),
            group=group,
            oid=oid,
            device_class=metadata.get("device_class"),
            state_class=metadata.get("state_class", SensorStateClass.MEASUREMENT),
            native_unit_of_measurement=metadata.get("unit"),
            suggested_display_precision=metadata.get("precision"),
            icon=metadata.get("icon"),
            source="snmp",
            discovery_method="api_oid",
        )
        sensors.append(DiscoveredSensor(description=sensor, initial_value=row_value))

    return sensors


async def _verify_snmp_sensor(snmp_client: SnmpClient, description: SensorDescription) -> SnmpValue | None:
    """Verify an SNMP OID returns a usable value."""
    if not description.oid:
        return None
    try:
        value = await snmp_client.async_get(description.oid)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("OID %s was not created because verification failed: %s", description.oid, err)
        return None
    if not _valid_value(value.value):
        return None
    return value


def _metadata_for_name(name: str) -> dict[str, Any]:
    """Return HA metadata for a MikroTik health name."""
    if name in HEALTH_NAME_MAP:
        return dict(HEALTH_NAME_MAP[name])
    if "voltage" in name:
        return dict(HEALTH_NAME_MAP["voltage"])
    if "temperature" in name or name.endswith("-temp"):
        if "sfp" in name:
            return dict(HEALTH_NAME_MAP["sfp-temperature"])
        return dict(HEALTH_NAME_MAP["temperature"])
    if "current" in name:
        return {
            "group": SensorGroup.POE if "poe" in name else SensorGroup.VOLTAGE,
            "device_class": SensorDeviceClass.CURRENT,
            "unit": "A",
            "precision": 3,
        }
    if "power" in name:
        return dict(HEALTH_NAME_MAP["power-consumption"])
    if "fan" in name and "speed" in name:
        return dict(HEALTH_NAME_MAP["fan1-speed"])
    return {"group": SensorGroup.SYSTEM, "state_class": None}


def _extract_name(row: dict[str, Any]) -> str | None:
    """Extract a health item name from an API row."""
    for key in ("name", "type", "sensor", ".id"):
        value = row.get(key)
        if value:
            return str(value)
    for key, value in row.items():
        if key not in {"oid", "value"} and value:
            return str(key)
    return None


def _extract_oid(row: dict[str, Any]) -> str | None:
    """Extract an OID from an API row."""
    for value in row.values():
        if isinstance(value, str) and re.fullmatch(r"(?:\d+\.)+\d+", value):
            return value
    return None


def _normalize_key(value: str) -> str:
    """Normalize a RouterOS health name into an entity key."""
    key = value.strip().lower().replace("_", "-").replace(" ", "-")
    return re.sub(r"[^a-z0-9-]+", "", key)


def _friendly_name(value: str) -> str:
    """Convert a RouterOS health key into a friendly entity suffix."""
    return _normalize_key(value).replace("-", " ").title().replace("Poe", "PoE").replace("Sfp", "SFP")


def _valid_value(value: Any) -> bool:
    """Return true if a sensor value should create an entity."""
    if value in (None, ""):
        return False
    if isinstance(value, str) and value.lower() in {"unknown", "none", "nan"}:
        return False
    return True


def normalize_sensor_value(value: Any, description: SensorDescription) -> Any:
    """Normalize SNMP values for HA states."""
    return _scale_value(value, description)


def _scale_value(value: Any, description: SensorDescription) -> Any:
    """Apply scaling and MikroTik voltage heuristics.

    MikroTik health values differ by RouterOS/device generation. Values from
    `/system health print oid` are usually already human-readable, while some
    older scalar OIDs return tenths. The heuristic below only scales large
    voltage/current values where the intended unit would otherwise be implausible.
    """
    if not isinstance(value, (int, float)):
        return value
    scaled = float(value) * description.scale
    if description.device_class == SensorDeviceClass.VOLTAGE and scaled > 100:
        scaled = scaled / 10
    if description.device_class == SensorDeviceClass.CURRENT and scaled > 20:
        scaled = scaled / 1000
    precision = description.suggested_display_precision
    if precision is not None:
        return round(scaled, int(precision))
    if scaled.is_integer():
        return int(scaled)
    return scaled
