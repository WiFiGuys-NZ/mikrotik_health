"""SNMP helper for MikroTik health OIDs."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DEFAULT_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class SnmpError(Exception):
    """Raised when SNMP polling fails."""


@dataclass(frozen=True, slots=True)
class SnmpValue:
    """SNMP value plus raw metadata."""

    oid: str
    value: Any
    raw_value: str


class SnmpClient:
    """Executor-wrapped SNMP v2c client."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        community: str,
        port: int,
        version: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the SNMP client."""
        self.hass = hass
        self.host = host
        self.community = community
        self.port = port
        self.version = version
        self.timeout = timeout

    async def async_get(self, oid: str) -> SnmpValue:
        """Read one OID."""
        return await self.hass.async_add_executor_job(self._get, oid)

    async def async_get_many(self, oids: list[str]) -> dict[str, SnmpValue]:
        """Read several OIDs."""
        return await self.hass.async_add_executor_job(self._get_many, oids)

    def _get_many(self, oids: list[str]) -> dict[str, SnmpValue]:
        """Blocking multi-OID read."""
        values: dict[str, SnmpValue] = {}
        for oid in oids:
            try:
                values[oid] = self._get(oid)
            except SnmpError as err:
                _LOGGER.debug("SNMP OID %s failed: %s", oid, err)
        return values

    def _get(self, oid: str) -> SnmpValue:
        """Blocking SNMP get using pysnmp."""
        if self.version not in {"2c", "2"}:
            raise SnmpError("Only SNMP v2c is currently supported")

        try:
            from pysnmp.hlapi import (
                CommunityData,
                ContextData,
                ObjectIdentity,
                ObjectType,
                SnmpEngine,
                UdpTransportTarget,
                getCmd,
            )
        except ImportError as err:  # pragma: no cover - handled by HA deps
            raise SnmpError("pysnmp is not installed") from err

        iterator = getCmd(
            SnmpEngine(),
            CommunityData(self.community, mpModel=1),
            UdpTransportTarget((self.host, self.port), timeout=self.timeout, retries=1),
            ContextData(),
            ObjectType(ObjectIdentity(oid)),
        )

        error_indication, error_status, error_index, var_binds = next(iterator)
        if error_indication:
            raise SnmpError(str(error_indication))
        if error_status:
            failed = error_index and var_binds[int(error_index) - 1][0] or "unknown"
            raise SnmpError(f"{error_status.prettyPrint()} at {failed}")

        for _name, value in var_binds:
            raw_value = value.prettyPrint()
            if raw_value.lower() in {"nosuchobject", "nosuchinstance", "endofmibview"}:
                raise SnmpError(raw_value)
            return SnmpValue(oid=oid, value=_coerce_value(raw_value), raw_value=raw_value)

        raise SnmpError("No SNMP value returned")


def _coerce_value(raw_value: str) -> int | float | str:
    """Convert SNMP values into useful Python primitives."""
    stripped = raw_value.strip()
    try:
        number = float(stripped)
    except ValueError:
        return stripped
    if number.is_integer():
        return int(number)
    return number
