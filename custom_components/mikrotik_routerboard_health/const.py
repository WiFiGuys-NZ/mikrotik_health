"""Constants for MikroTik RouterBOARD Health."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
    UnitOfTemperature,
)

DOMAIN: Final = "mikrotik_routerboard_health"
MANUFACTURER: Final = "MikroTik"

CONF_API_PORT: Final = "api_port"
CONF_API_SSL: Final = "api_ssl"
CONF_POLL_INTERVAL: Final = "poll_interval"
CONF_SNMP_COMMUNITY: Final = "snmp_community"
CONF_SNMP_PORT: Final = "snmp_port"
CONF_SNMP_VERSION: Final = "snmp_version"
CONF_ENABLED_GROUPS: Final = "enabled_groups"
CONF_REDISCOVER: Final = "rediscover"

DEFAULT_API_PORT: Final = 8728
DEFAULT_API_SSL: Final = False
DEFAULT_POLL_INTERVAL: Final = 60
DEFAULT_SNMP_COMMUNITY: Final = "public"
DEFAULT_SNMP_PORT: Final = 161
DEFAULT_SNMP_VERSION: Final = "2c"
DEFAULT_TIMEOUT: Final = 10

ATTR_DISCOVERY_METHOD: Final = "discovery_method"
ATTR_OID: Final = "oid"
ATTR_RAW_VALUE: Final = "raw_value"
ATTR_SOURCE: Final = "source"


class SensorGroup(StrEnum):
    """Supported sensor groups."""

    VOLTAGE = "voltage"
    TEMPERATURE = "temperature"
    POE = "poe"
    FAN = "fan"
    SFP = "sfp"
    SYSTEM = "system"


DEFAULT_ENABLED_GROUPS: Final = [
    SensorGroup.VOLTAGE,
    SensorGroup.TEMPERATURE,
    SensorGroup.POE,
    SensorGroup.FAN,
    SensorGroup.SFP,
    SensorGroup.SYSTEM,
]


@dataclass(frozen=True, slots=True)
class SensorDescription:
    """Description of a discovered health sensor."""

    key: str
    name: str
    group: SensorGroup
    oid: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT
    native_unit_of_measurement: str | None = None
    suggested_display_precision: int | None = None
    entity_category: str | None = None
    icon: str | None = None
    scale: float = 1.0
    source: str = "snmp"
    discovery_method: str = "known_oid"


KNOWN_HEALTH_OIDS: Final[tuple[SensorDescription, ...]] = (
    SensorDescription(
        key="input_voltage",
        name="Input voltage",
        group=SensorGroup.VOLTAGE,
        oid="1.3.6.1.4.1.14988.1.1.3.8.0",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
    ),
    SensorDescription(
        key="temperature",
        name="Temperature",
        group=SensorGroup.TEMPERATURE,
        oid="1.3.6.1.4.1.14988.1.1.3.10.0",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    SensorDescription(
        key="processor_temperature",
        name="Processor temperature",
        group=SensorGroup.TEMPERATURE,
        oid="1.3.6.1.4.1.14988.1.1.3.11.0",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    SensorDescription(
        key="voltage_3v3",
        name="3.3V rail",
        group=SensorGroup.VOLTAGE,
        oid="1.3.6.1.4.1.14988.1.1.3.2.0",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
    ),
    SensorDescription(
        key="voltage_5v",
        name="5V rail",
        group=SensorGroup.VOLTAGE,
        oid="1.3.6.1.4.1.14988.1.1.3.3.0",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
    ),
    SensorDescription(
        key="voltage_12v",
        name="12V rail",
        group=SensorGroup.VOLTAGE,
        oid="1.3.6.1.4.1.14988.1.1.3.4.0",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
    ),
)

SYSTEM_SENSOR_DESCRIPTIONS: Final[tuple[SensorDescription, ...]] = (
    SensorDescription(
        key="routeros_version",
        name="RouterOS version",
        group=SensorGroup.SYSTEM,
        state_class=None,
        entity_category="diagnostic",
        icon="mdi:router-network",
        source="api",
        discovery_method="api_device_info",
    ),
    SensorDescription(
        key="firmware_version",
        name="Firmware version",
        group=SensorGroup.SYSTEM,
        state_class=None,
        entity_category="diagnostic",
        icon="mdi:chip",
        source="api",
        discovery_method="api_device_info",
    ),
    SensorDescription(
        key="board_name",
        name="Board name",
        group=SensorGroup.SYSTEM,
        state_class=None,
        entity_category="diagnostic",
        icon="mdi:developer-board",
        source="api",
        discovery_method="api_device_info",
    ),
    SensorDescription(
        key="identity",
        name="Device identity",
        group=SensorGroup.SYSTEM,
        state_class=None,
        entity_category="diagnostic",
        icon="mdi:identifier",
        source="api",
        discovery_method="api_device_info",
    ),
    SensorDescription(
        key="uptime",
        name="Uptime",
        group=SensorGroup.SYSTEM,
        state_class=None,
        entity_category="diagnostic",
        icon="mdi:clock-outline",
        source="api",
        discovery_method="api_device_info",
    ),
)

HEALTH_NAME_MAP: Final[dict[str, dict[str, object]]] = {
    "voltage": {
        "group": SensorGroup.VOLTAGE,
        "device_class": SensorDeviceClass.VOLTAGE,
        "unit": UnitOfElectricPotential.VOLT,
        "precision": 2,
    },
    "board-voltage": {
        "group": SensorGroup.VOLTAGE,
        "device_class": SensorDeviceClass.VOLTAGE,
        "unit": UnitOfElectricPotential.VOLT,
        "precision": 2,
    },
    "psu1-voltage": {
        "group": SensorGroup.VOLTAGE,
        "device_class": SensorDeviceClass.VOLTAGE,
        "unit": UnitOfElectricPotential.VOLT,
        "precision": 2,
    },
    "poe-out-voltage": {
        "group": SensorGroup.POE,
        "device_class": SensorDeviceClass.VOLTAGE,
        "unit": UnitOfElectricPotential.VOLT,
        "precision": 2,
    },
    "poe-out-current": {
        "group": SensorGroup.POE,
        "device_class": SensorDeviceClass.CURRENT,
        "unit": UnitOfElectricCurrent.AMPERE,
        "precision": 3,
    },
    "poe-out-power": {
        "group": SensorGroup.POE,
        "device_class": SensorDeviceClass.POWER,
        "unit": UnitOfPower.WATT,
        "precision": 2,
    },
    "temperature": {
        "group": SensorGroup.TEMPERATURE,
        "device_class": SensorDeviceClass.TEMPERATURE,
        "unit": UnitOfTemperature.CELSIUS,
        "precision": 1,
    },
    "cpu-temperature": {
        "group": SensorGroup.TEMPERATURE,
        "device_class": SensorDeviceClass.TEMPERATURE,
        "unit": UnitOfTemperature.CELSIUS,
        "precision": 1,
    },
    "sfp-temperature": {
        "group": SensorGroup.SFP,
        "device_class": SensorDeviceClass.TEMPERATURE,
        "unit": UnitOfTemperature.CELSIUS,
        "precision": 1,
    },
    "fan1-speed": {
        "group": SensorGroup.FAN,
        "unit": REVOLUTIONS_PER_MINUTE,
        "precision": 0,
        "icon": "mdi:fan",
    },
    "fan2-speed": {
        "group": SensorGroup.FAN,
        "unit": REVOLUTIONS_PER_MINUTE,
        "precision": 0,
        "icon": "mdi:fan",
    },
    "fan-mode": {
        "group": SensorGroup.FAN,
        "state_class": None,
        "icon": "mdi:fan-auto",
    },
    "power-consumption": {
        "group": SensorGroup.VOLTAGE,
        "device_class": SensorDeviceClass.POWER,
        "unit": UnitOfPower.WATT,
        "precision": 2,
    },
    "cpu-load": {
        "group": SensorGroup.SYSTEM,
        "unit": PERCENTAGE,
        "precision": 0,
        "icon": "mdi:cpu-64-bit",
    },
}
