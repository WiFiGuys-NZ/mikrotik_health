"""Coordinator for MikroTik RouterBOARD Health."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import RouterBoardInfo, RouterOsApiClient, RouterOsCannotConnect, RouterOsInvalidAuth
from .const import (
    CONF_API_PORT,
    CONF_API_SSL,
    CONF_ENABLED_GROUPS,
    CONF_POLL_INTERVAL,
    CONF_SNMP_COMMUNITY,
    CONF_SNMP_PORT,
    CONF_SNMP_VERSION,
    DEFAULT_API_PORT,
    DEFAULT_API_SSL,
    DEFAULT_ENABLED_GROUPS,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_SNMP_COMMUNITY,
    DEFAULT_SNMP_PORT,
    DEFAULT_SNMP_VERSION,
    DOMAIN,
    SensorDescription,
)
from .discovery import DiscoveredSensor, async_discover_sensors, normalize_sensor_value
from .snmp import SnmpClient

_LOGGER = logging.getLogger(__name__)


class MikroTikHealthCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll MikroTik RouterBOARD health values."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.entry = entry
        self.device_info: RouterBoardInfo | None = None
        self.discovered_sensors: list[DiscoveredSensor] = []
        self.sensor_descriptions: dict[str, SensorDescription] = {}
        self._api_client = self._build_api_client(hass, entry)
        self._snmp_client = self._build_snmp_client(hass, entry)

        poll_interval = entry.options.get(CONF_POLL_INTERVAL, entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=int(poll_interval)),
            config_entry=entry,
        )

    async def _async_setup(self) -> None:
        """Discover device and sensors before polling."""
        try:
            self.device_info = await self._api_client.async_get_routerboard_info()
        except RouterOsInvalidAuth:
            self._create_issue("invalid_auth", "RouterOS API authentication failed.")
            raise
        except RouterOsCannotConnect:
            self._create_issue("cannot_connect", "RouterOS API could not be reached.")
            raise

        enabled_groups = self.entry.options.get(CONF_ENABLED_GROUPS, self.entry.data.get(CONF_ENABLED_GROUPS, DEFAULT_ENABLED_GROUPS))
        self.discovered_sensors = await async_discover_sensors(
            self.device_info,
            self._snmp_client,
            [str(group) for group in enabled_groups],
        )
        self.sensor_descriptions = {sensor.description.key: sensor.description for sensor in self.discovered_sensors}

        if not [sensor for sensor in self.discovered_sensors if sensor.description.source == "snmp"]:
            self._create_issue("snmp_failed", "No SNMP health values could be verified. Confirm SNMP is enabled and reachable.")

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch current sensor values."""
        if self.device_info is None:
            self.device_info = await self._api_client.async_get_routerboard_info()

        data: dict[str, Any] = {"online": True}
        raw: dict[str, str] = {}
        api_values = self._api_sensor_values()

        snmp_oids = [
            sensor.description.oid
            for sensor in self.discovered_sensors
            if sensor.description.source == "snmp" and sensor.description.oid
        ]
        snmp_values = await self._snmp_client.async_get_many(snmp_oids)

        for sensor in self.discovered_sensors:
            description = sensor.description
            if description.source == "api":
                data[description.key] = api_values.get(description.key)
                continue
            if not description.oid:
                data[description.key] = None
                continue
            value = snmp_values.get(description.oid)
            if value is None:
                data[description.key] = None
                continue
            data[description.key] = normalize_sensor_value(value.value, description)
            raw[description.key] = value.raw_value

        data["_raw"] = raw
        if snmp_oids and not snmp_values:
            data["online"] = False
            self._create_issue("snmp_failed", "SNMP polling failed. Entities have been marked unavailable.")
        else:
            self._delete_issue("snmp_failed")
        return data

    def _api_sensor_values(self) -> dict[str, Any]:
        """Return static API-backed sensor values."""
        info = self.device_info
        if info is None:
            return {}
        return {
            "routeros_version": info.routeros_version,
            "firmware_version": info.firmware_version,
            "board_name": info.board_name,
            "identity": info.identity,
            "uptime": info.uptime,
        }

    def _build_api_client(self, hass: HomeAssistant, entry: ConfigEntry) -> RouterOsApiClient:
        """Build an API client from config entry data and options."""
        return RouterOsApiClient(
            hass=hass,
            host=entry.data["host"],
            username=entry.data["username"],
            password=entry.data["password"],
            port=int(entry.options.get(CONF_API_PORT, entry.data.get(CONF_API_PORT, DEFAULT_API_PORT))),
            use_ssl=bool(entry.options.get(CONF_API_SSL, entry.data.get(CONF_API_SSL, DEFAULT_API_SSL))),
        )

    def _build_snmp_client(self, hass: HomeAssistant, entry: ConfigEntry) -> SnmpClient:
        """Build an SNMP client from config entry data and options."""
        return SnmpClient(
            hass=hass,
            host=entry.data["host"],
            community=entry.options.get(CONF_SNMP_COMMUNITY, entry.data.get(CONF_SNMP_COMMUNITY, DEFAULT_SNMP_COMMUNITY)),
            port=int(entry.options.get(CONF_SNMP_PORT, entry.data.get(CONF_SNMP_PORT, DEFAULT_SNMP_PORT))),
            version=entry.options.get(CONF_SNMP_VERSION, entry.data.get(CONF_SNMP_VERSION, DEFAULT_SNMP_VERSION)),
        )

    def _create_issue(self, issue_id: str, message: str) -> None:
        """Create a Home Assistant repairs issue."""
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{self.entry.entry_id}_{issue_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue_id,
            translation_placeholders={"name": self.entry.title, "message": message},
        )

    def _delete_issue(self, issue_id: str) -> None:
        """Delete a repairs issue."""
        ir.async_delete_issue(self.hass, DOMAIN, f"{self.entry.entry_id}_{issue_id}")
