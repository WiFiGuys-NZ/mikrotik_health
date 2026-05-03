"""RouterOS API helper."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import ssl
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DEFAULT_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class RouterOsApiError(Exception):
    """Base RouterOS API error."""


class RouterOsCannotConnect(RouterOsApiError):
    """Raised when RouterOS API cannot connect."""


class RouterOsInvalidAuth(RouterOsApiError):
    """Raised when RouterOS authentication fails."""


@dataclass(slots=True)
class RouterBoardInfo:
    """Device details discovered from RouterOS API."""

    identity: str
    model: str | None = None
    serial_number: str | None = None
    routeros_version: str | None = None
    firmware_version: str | None = None
    board_name: str | None = None
    mac_address: str | None = None
    uptime: str | None = None
    health_rows: list[dict[str, Any]] = field(default_factory=list)
    health_oid_rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def stable_id(self) -> str:
        """Return the best available stable device identifier."""
        for value in (self.serial_number, self.mac_address, self.identity):
            if value:
                return str(value).lower().replace(":", "").replace(" ", "_")
        return "unknown"


class RouterOsApiClient:
    """Small executor-wrapped RouterOS API client."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        username: str,
        password: str,
        port: int,
        use_ssl: bool,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the client."""
        self.hass = hass
        self.host = host
        self.username = username
        self.password = password
        self.port = port
        self.use_ssl = use_ssl
        self.timeout = timeout

    async def async_get_routerboard_info(self) -> RouterBoardInfo:
        """Return RouterBOARD info from RouterOS API."""
        return await self.hass.async_add_executor_job(self._get_routerboard_info)

    def _get_routerboard_info(self) -> RouterBoardInfo:
        """Fetch RouterBOARD info using librouteros."""
        try:
            import librouteros
            from librouteros.exceptions import TrapError
        except ImportError as err:  # pragma: no cover - handled by HA deps
            raise RouterOsCannotConnect("librouteros is not installed") from err

        api = None
        try:
            ssl_wrapper = ssl.create_default_context().wrap_socket if self.use_ssl else None
            api = librouteros.connect(
                host=self.host,
                username=self.username,
                password=self.password,
                port=self.port,
                ssl_wrapper=ssl_wrapper,
                timeout=self.timeout,
            )
            identity_rows = self._safe_path(api, "/system/identity")
            resource_rows = self._safe_path(api, "/system/resource")
            routerboard_rows = self._safe_path(api, "/system/routerboard")
            interface_rows = self._safe_path(api, "/interface/ethernet")
            health_rows = self._safe_path(api, "/system/health")
            health_oid_rows = self._safe_path(api, "/system/health", "print", {"oid": ""})
        except TrapError as err:
            message = str(err).lower()
            if "invalid" in message or "failure" in message or "not allowed" in message:
                raise RouterOsInvalidAuth("RouterOS authentication failed") from err
            raise RouterOsCannotConnect("RouterOS API returned an error") from err
        except OSError as err:
            raise RouterOsCannotConnect("Could not connect to RouterOS API") from err
        except Exception as err:  # noqa: BLE001
            message = str(err).lower()
            if "authentication" in message or "invalid user" in message:
                raise RouterOsInvalidAuth("RouterOS authentication failed") from err
            raise RouterOsCannotConnect("Could not read RouterOS API data") from err
        finally:
            if api is not None:
                close = getattr(api, "close", None)
                if close:
                    close()

        identity = self._first(identity_rows).get("name") or self.host
        resource = self._first(resource_rows)
        routerboard = self._first(routerboard_rows)
        mac_address = self._first_mac(interface_rows)

        return RouterBoardInfo(
            identity=str(identity),
            model=self._pick(resource, "board-name", "platform") or self._pick(routerboard, "model"),
            serial_number=self._pick(routerboard, "serial-number"),
            routeros_version=self._pick(resource, "version"),
            firmware_version=self._pick(routerboard, "current-firmware", "upgrade-firmware"),
            board_name=self._pick(resource, "board-name") or self._pick(routerboard, "board-name"),
            mac_address=mac_address,
            uptime=self._pick(resource, "uptime"),
            health_rows=health_rows,
            health_oid_rows=health_oid_rows,
        )

    @staticmethod
    def _safe_path(api: Any, path: str, command: str | None = None, args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Read an API path and return rows, or an empty list if unsupported."""
        try:
            resource = api.path(*[part for part in path.split("/") if part])
            if command:
                rows = resource(command, **(args or {}))
            else:
                rows = resource.select()
            return [dict(row) for row in rows]
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("RouterOS API path %s unavailable: %s", path, err)
            return []

    @staticmethod
    def _first(rows: list[dict[str, Any]]) -> dict[str, Any]:
        """Return the first row from a list."""
        return rows[0] if rows else {}

    @staticmethod
    def _pick(row: dict[str, Any], *keys: str) -> str | None:
        """Pick the first populated key from a RouterOS row."""
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return str(value)
        return None

    @classmethod
    def _first_mac(cls, rows: list[dict[str, Any]]) -> str | None:
        """Return the first ethernet MAC address."""
        for row in rows:
            value = cls._pick(row, "mac-address", "orig-mac-address")
            if value:
                return value
        return None
