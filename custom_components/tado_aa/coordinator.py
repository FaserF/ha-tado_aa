"""DataUpdateCoordinator for Tado Auto-Assist."""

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


class TadoAACoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate Tado geofencing and open-window auto-assist."""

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
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=max(10, interval)),
        )
        self.entry = entry
        self._tado: Any = None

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

    def _run_tado_sync(self) -> dict[str, Any]:
        """Connect to Tado and evaluate geofencing + open windows synchronously."""
        from PyTado.interface import Tado

        username = str(self.entry.data.get(CONF_USERNAME, ""))
        password = str(self.entry.data.get(CONF_PASSWORD, ""))
        token_file = self.hass.config.path(f".tado_aa_{self.entry.entry_id}_token")

        if self._tado is None:
            self._tado = Tado(username=username, password=password, token_file_path=token_file)

        home_state = self._tado.get_home_state()
        presence = str(home_state.get("presence", "HOME"))
        zones = self._tado.get_zones()
        open_windows = 0
        actions_taken = 0

        for zone in zones:
            zone_id = zone.get("id")
            if zone_id is None:
                continue
            state = self._tado.get_state(zone_id)
            if state.get("openWindowDetected"):
                open_windows += 1
                if self.auto_assist_enabled and not state.get("openWindow"):
                    self._tado.set_open_window(zone_id)
                    actions_taken += 1

            if self.auto_assist_enabled and self.enable_temp_limit:
                setting = state.get("setting") or {}
                temp_c = (setting.get("temperature") or {}).get("celsius")
                if temp_c is not None:
                    if float(temp_c) < self.min_temp:
                        self._tado.set_zone_overlay(zone_id, 0, set_temp=self.min_temp)
                        actions_taken += 1
                    elif float(temp_c) > self.max_temp:
                        self._tado.set_zone_overlay(zone_id, 0, set_temp=self.max_temp)
                        actions_taken += 1

        if self.auto_assist_enabled:
            devices = self._tado.get_devices()
            anyone_home = any(
                (d.get("location") or {}).get("atHome")
                for d in devices
                if d.get("settings", {}).get("geoTrackingEnabled")
            )
            if anyone_home and presence != "HOME":
                self._tado.set_home()
                presence = "HOME"
                actions_taken += 1
            elif not anyone_home and presence == "HOME" and any(
                d.get("settings", {}).get("geoTrackingEnabled") for d in devices
            ):
                self._tado.set_away()
                presence = "AWAY"
                actions_taken += 1

        return {
            "presence": presence,
            "zones_count": len(zones),
            "open_windows": open_windows,
            "actions_taken": actions_taken,
        }

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch Tado state and run auto-assist logic."""
        session = async_get_clientsession(self.hass)
        addon = await detect_legacy_tado_addon(session)
        if addon.found and addon.running:
            create_legacy_addon_issue(self.hass, self.entry.entry_id, addon.slug)
        else:
            clear_legacy_addon_issue(self.hass, self.entry.entry_id)

        try:
            return await self.hass.async_add_executor_job(self._run_tado_sync)
        except Exception as err:
            raise UpdateFailed(f"Tado Auto-Assist update failed: {err}") from err
