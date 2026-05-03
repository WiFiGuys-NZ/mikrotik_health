"""Tests for MikroTik RouterBOARD health discovery helpers."""

from __future__ import annotations

from custom_components.mikrotik_routerboard_health.api import RouterBoardInfo
from custom_components.mikrotik_routerboard_health.const import SensorGroup
from custom_components.mikrotik_routerboard_health.discovery import (
    _api_oid_sensors,
    normalize_sensor_value,
)


def test_api_oid_rows_create_sensor_descriptions() -> None:
    """RouterOS API OID rows should become discovered sensors."""
    info = RouterBoardInfo(
        identity="test-router",
        health_rows=[{"name": "voltage", "value": "24.1"}],
        health_oid_rows=[{"name": "voltage", "oid": "1.3.6.1.4.1.14988.1.1.3.8.0"}],
    )

    sensors = _api_oid_sensors(info)

    assert len(sensors) == 1
    assert sensors[0].description.key == "voltage"
    assert sensors[0].description.group == SensorGroup.VOLTAGE
    assert sensors[0].description.oid == "1.3.6.1.4.1.14988.1.1.3.8.0"


def test_voltage_tenths_are_scaled() -> None:
    """Older MikroTik voltage OIDs may return tenths."""
    info = RouterBoardInfo(
        identity="test-router",
        health_oid_rows=[{"name": "voltage", "oid": "1.3.6.1.4.1.14988.1.1.3.8.0"}],
    )
    description = _api_oid_sensors(info)[0].description

    assert normalize_sensor_value(241, description) == 24.1
