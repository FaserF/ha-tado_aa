"""DataUpdateCoordinator for Tado Auto-Assist (multi-account + MFA support)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_AUTO_ASSIST_ENABLED,
    CONF_CHECK_INTERVAL,
    CONF_ENABLE_TEMP_LIMIT,
    CONF_MAX_TEMP,
    CONF_MIN_TEMP,
    CONF_PASSWORD,
    CONF_USERNAME,
    DEFAULT_CHECK_INTERVAL,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DOMAIN,
)
from .migration import detect_legacy_tado_addon
from .repairs import clear_legacy_addon_issue, create_legacy_addon_issue

_LOGGER = logging.getLogger(__name__)


def create_tado_client(username: str, password: str, token_file: str) -> Any:
    """Instantiate PyTado Tado client across PyTado versions."""
    import inspect

    from PyTado.interface import Tado

    params = inspect.signature(Tado.__init__).parameters
    kwargs: dict[str, Any] = {"token_file_path": token_file}
    if "username" in params:
        kwargs["username"] = username
    if "password" in params:
        kwargs["password"] = password
    return Tado(**kwargs)


class TadoAACoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate Tado geofencing and open-window auto-assist across accounts."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        interval = int(
            entry.options.get(
                CONF_CHECK_INTERVAL,
                entry.data.get(CONF_CHECK_INTERVAL, DEFAULT_CHECK_INTERVAL),
            )
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=max(10, interval)),
        )
        self.entry = entry
        self._clients: dict[str, Any] = {}

    @property
    def accounts(self) -> list[dict[str, Any]]:
        """Return configured accounts (multi-account + single-account fallback)."""
        accts = self.entry.options.get("accounts", self.entry.data.get("accounts"))
        if isinstance(accts, list) and accts:
            return [a for a in accts if isinstance(a, dict) and a.get(CONF_USERNAME)]
        username = str(self.entry.data.get(CONF_USERNAME, "")).strip()
        if username:
            return [
                {
                    CONF_USERNAME: username,
                    CONF_PASSWORD: self.entry.data.get(CONF_PASSWORD, ""),
                    CONF_MIN_TEMP: self.min_temp,
                    CONF_MAX_TEMP: self.max_temp,
                }
            ]
        return []

    @property
    def auto_assist_enabled(self) -> bool:
        """Return True if Auto-Assist actions are enabled."""
        return bool(
            self.entry.options.get(
                CONF_AUTO_ASSIST_ENABLED,
                self.entry.data.get(CONF_AUTO_ASSIST_ENABLED, True),
            )
        )

    @property
    def enable_temp_limit(self) -> bool:
        """Return True if min/max temperature limits are enforced."""
        return bool(
            self.entry.options.get(
                CONF_ENABLE_TEMP_LIMIT,
                self.entry.data.get(CONF_ENABLE_TEMP_LIMIT, True),
            )
        )

    @property
    def min_temp(self) -> int:
        """Return minimum allowed target temperature."""
        return int(
            self.entry.options.get(
                CONF_MIN_TEMP, self.entry.data.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)
            )
        )

    @property
    def max_temp(self) -> int:
        """Return maximum allowed target temperature."""
        return int(
            self.entry.options.get(
                CONF_MAX_TEMP, self.entry.data.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)
            )
        )

    def _run_account_sync(self, acct: dict[str, Any], idx: int) -> dict[str, Any]:
        """Run Tado Auto-Assist for a single account."""

        username = str(acct.get(CONF_USERNAME, ""))
        password = str(acct.get(CONF_PASSWORD, ""))
        min_t = int(acct.get(CONF_MIN_TEMP, self.min_temp))
        max_t = int(acct.get(CONF_MAX_TEMP, self.max_temp))
        token_file = self.hass.config.path(f".tado_aa_{self.entry.entry_id}_{idx}_token")

        client = self._clients.get(username)
        if client is None:
            client = create_tado_client(username, password, token_file)
            self._clients[username] = client

        if hasattr(client, "device_activation_status"):
            status = client.device_activation_status()
            if status == "PENDING":
                res = client.device_verification_url()
                url = f"{res[0]}?user_code={res[1]}" if isinstance(res, tuple) else str(res)
                return {
                    "username": username,
                    "presence": "PENDING_MFA",
                    "verification_url": url,
                    "zones_count": 0,
                    "open_windows": 0,
                    "actions_taken": 0,
                }

        home_state = client.get_home_state()
        presence = str(home_state.get("presence", "HOME"))
        zones = client.get_zones()
        open_windows = 0
        actions_taken = 0

        for zone in zones:
            zone_id = zone.get("id")
            if zone_id is None:
                continue
            state = client.get_state(zone_id)
            if state.get("openWindowDetected"):
                open_windows += 1
                if self.auto_assist_enabled and not state.get("openWindow"):
                    client.set_open_window(zone_id)
                    actions_taken += 1

            if self.auto_assist_enabled and self.enable_temp_limit:
                setting = state.get("setting") or {}
                temp_c = (setting.get("temperature") or {}).get("celsius")
                if temp_c is not None:
                    if float(temp_c) < min_t:
                        client.set_zone_overlay(zone_id, 0, set_temp=min_t)
                        actions_taken += 1
                    elif float(temp_c) > max_t:
                        client.set_zone_overlay(zone_id, 0, set_temp=max_t)
                        actions_taken += 1

        if self.auto_assist_enabled:
            devices = client.get_devices()
            geo_devices = [d for d in devices if d.get("settings", {}).get("geoTrackingEnabled")]
            anyone_home = any((d.get("location") or {}).get("atHome") for d in geo_devices)
            if anyone_home and presence != "HOME":
                client.set_home()
                presence = "HOME"
                actions_taken += 1
            elif not anyone_home and presence == "HOME" and geo_devices:
                client.set_away()
                presence = "AWAY"
                actions_taken += 1

        return {
            "username": username,
            "presence": presence,
            "zones_count": len(zones),
            "open_windows": open_windows,
            "actions_taken": actions_taken,
        }

    def _run_all_sync(self) -> dict[str, Any]:
        results = [self._run_account_sync(acct, idx) for idx, acct in enumerate(self.accounts)]
        presences = [r["presence"] for r in results]
        return {
            "presence": (
                "PENDING_MFA"
                if "PENDING_MFA" in presences
                else ("HOME" if "HOME" in presences else (presences[0] if presences else "UNKNOWN"))
            ),
            "zones_count": sum(r["zones_count"] for r in results),
            "open_windows": sum(r["open_windows"] for r in results),
            "actions_taken": sum(r["actions_taken"] for r in results),
            "accounts": results,
        }

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch Tado state and run auto-assist logic for all accounts."""
        session = async_get_clientsession(self.hass)
        addon = await detect_legacy_tado_addon(session, self.hass)
        if addon.found and addon.running:
            create_legacy_addon_issue(self.hass, self.entry.entry_id, addon.slug)
        else:
            clear_legacy_addon_issue(self.hass, self.entry.entry_id)

        try:
            return await self.hass.async_add_executor_job(self._run_all_sync)
        except Exception as err:
            raise UpdateFailed(f"Tado Auto-Assist update failed: {err}") from err
