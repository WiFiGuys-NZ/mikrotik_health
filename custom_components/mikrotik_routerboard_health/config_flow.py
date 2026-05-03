"""Config flow for MikroTik RouterBOARD Health."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .api import RouterOsApiClient, RouterOsCannotConnect, RouterOsInvalidAuth
from .const import (
    CONF_API_PORT,
    CONF_API_SSL,
    CONF_ENABLED_GROUPS,
    CONF_POLL_INTERVAL,
    CONF_REDISCOVER,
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
    SensorGroup,
)
from .discovery import async_discover_sensors
from .snmp import SnmpClient

_LOGGER = logging.getLogger(__name__)


class MikroTikHealthConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                validation = await _async_validate_input(self.hass, user_input)
            except RouterOsInvalidAuth:
                errors["base"] = "invalid_auth"
            except RouterOsCannotConnect:
                errors["base"] = "cannot_connect"
            except SnmpValidationError:
                errors["base"] = "snmp_failed"
            except NoHealthSensorsError:
                errors["base"] = "no_health_sensors"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected validation failure")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(validation["unique_id"])
                self._abort_if_unique_id_configured(updates={CONF_HOST: user_input[CONF_HOST]})
                return self.async_create_entry(title=validation["title"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> MikroTikHealthOptionsFlow:
        """Return the options flow."""
        return MikroTikHealthOptionsFlow(config_entry)


class MikroTikHealthOptionsFlow(config_entries.OptionsFlow):
    """Handle options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage options."""
        if user_input is not None:
            options = dict(user_input)
            options.pop(CONF_REDISCOVER, None)
            return self.async_create_entry(title="", data=options)

        data = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_POLL_INTERVAL, default=data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=15, max=3600)),
                    vol.Required(CONF_SNMP_COMMUNITY, default=data.get(CONF_SNMP_COMMUNITY, DEFAULT_SNMP_COMMUNITY)): str,
                    vol.Required(CONF_SNMP_PORT, default=data.get(CONF_SNMP_PORT, DEFAULT_SNMP_PORT)): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                    vol.Required(CONF_API_PORT, default=data.get(CONF_API_PORT, DEFAULT_API_PORT)): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                    vol.Required(CONF_API_SSL, default=data.get(CONF_API_SSL, DEFAULT_API_SSL)): bool,
                    vol.Required(CONF_ENABLED_GROUPS, default=data.get(CONF_ENABLED_GROUPS, DEFAULT_ENABLED_GROUPS)): _sensor_group_selector(),
                    vol.Optional(CONF_REDISCOVER, default=False): bool,
                }
            ),
        )


class SnmpValidationError(Exception):
    """Raised when SNMP validation fails."""


class NoHealthSensorsError(Exception):
    """Raised when no health sensors are discovered."""


async def _async_validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    """Validate user input and return entry metadata."""
    api_client = RouterOsApiClient(
        hass=hass,
        host=data[CONF_HOST],
        username=data[CONF_USERNAME],
        password=data[CONF_PASSWORD],
        port=data[CONF_API_PORT],
        use_ssl=data[CONF_API_SSL],
    )
    device_info = await api_client.async_get_routerboard_info()
    if "mikrotik" not in " ".join(filter(None, [device_info.model, device_info.board_name, device_info.routeros_version])).lower():
        _LOGGER.debug("Device did not explicitly identify as MikroTik, continuing with RouterOS API evidence")

    snmp_client = SnmpClient(
        hass=hass,
        host=data[CONF_HOST],
        community=data[CONF_SNMP_COMMUNITY],
        port=data[CONF_SNMP_PORT],
        version=data[CONF_SNMP_VERSION],
    )
    discovered = await async_discover_sensors(device_info, snmp_client, [str(group) for group in DEFAULT_ENABLED_GROUPS])
    if not discovered:
        raise NoHealthSensorsError
    if not [sensor for sensor in discovered if sensor.description.source == "snmp"]:
        raise SnmpValidationError

    return {
        "title": f"MikroTik {device_info.identity}",
        "unique_id": device_info.stable_id,
    }


def _user_schema() -> vol.Schema:
    """Return the user form schema."""
    return vol.Schema(
        {
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(CONF_API_PORT, default=DEFAULT_API_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_API_SSL, default=DEFAULT_API_SSL): bool,
            vol.Required(CONF_SNMP_COMMUNITY, default=DEFAULT_SNMP_COMMUNITY): str,
            vol.Required(CONF_SNMP_VERSION, default=DEFAULT_SNMP_VERSION): vol.In(["2c"]),
            vol.Required(CONF_SNMP_PORT, default=DEFAULT_SNMP_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_POLL_INTERVAL, default=DEFAULT_POLL_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=15, max=3600)),
            vol.Required(CONF_ENABLED_GROUPS, default=DEFAULT_ENABLED_GROUPS): _sensor_group_selector(),
        }
    )


def _sensor_group_selector() -> selector.SelectSelector:
    """Return a multi-select selector for sensor groups."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                selector.SelectOptionDict(value=group.value, label=group.value.replace("_", " ").title())
                for group in SensorGroup
            ],
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
        )
    )
