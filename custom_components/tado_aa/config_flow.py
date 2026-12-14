"""Config flow for Tado Auto-Assist integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_AUTO_ASSIST_ENABLED,
    CONF_CHECK_INTERVAL,
    CONF_ENABLE_TEMP_LIMIT,
    CONF_MAX_TEMP,
    CONF_MIGRATED_FROM_ADDON,
    CONF_MIN_TEMP,
    CONF_PASSWORD,
    CONF_USERNAME,
    DEFAULT_CHECK_INTERVAL,
    DEFAULT_MAX_TEMP,
    DEFAULT_MIN_TEMP,
    DOMAIN,
)
from .migration import detect_legacy_tado_addon, stop_legacy_tado_addon


class TadoAAConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle config flow for Tado Auto-Assist."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle initial setup with automatic legacy add-on detection."""
        session = async_get_clientsession(self.hass)
        addon = await detect_legacy_tado_addon(session)

        if user_input is not None:
            username = str(user_input[CONF_USERNAME]).strip()
            await self.async_set_unique_id(username.lower())
            self._abort_if_unique_id_configured()

            migrated = False
            if addon.found:
                migrated = True
                if addon.running and addon.slug:
                    await stop_legacy_tado_addon(session, addon.slug)

            return self.async_create_entry(
                title=f"Tado Auto-Assist ({username})",
                data={
                    **user_input,
                    CONF_USERNAME: username,
                    CONF_MIGRATED_FROM_ADDON: migrated,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=addon.username if addon.found else ""): str,
                vol.Required(CONF_PASSWORD, default=addon.password if addon.found else ""): str,
                vol.Required(CONF_MIN_TEMP, default=addon.min_temp if addon.found else DEFAULT_MIN_TEMP): int,
                vol.Required(CONF_MAX_TEMP, default=addon.max_temp if addon.found else DEFAULT_MAX_TEMP): int,
                vol.Required(CONF_ENABLE_TEMP_LIMIT, default=True): bool,
                vol.Required(CONF_CHECK_INTERVAL, default=DEFAULT_CHECK_INTERVAL): int,
                vol.Required(CONF_AUTO_ASSIST_ENABLED, default=True): bool,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            description_placeholders={
                "migration_status": (
                    f"Detected legacy add-on ({addon.slug}). Credentials & limits pre-filled and add-on will be stopped."
                    if addon.found
                    else "Enter your Tado account credentials and temperature limits."
                )
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return options flow."""
        return TadoAAOptionsFlow()


class TadoAAOptionsFlow(OptionsFlow):
    """Handle Tado Auto-Assist options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage Tado Auto-Assist options."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self.async_create_entry(title="", data={**self.config_entry.options, **user_input})

        schema = vol.Schema(
            {
                vol.Required(CONF_MIN_TEMP, default=current.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)): int,
                vol.Required(CONF_MAX_TEMP, default=current.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)): int,
                vol.Required(CONF_ENABLE_TEMP_LIMIT, default=current.get(CONF_ENABLE_TEMP_LIMIT, True)): bool,
                vol.Required(CONF_CHECK_INTERVAL, default=current.get(CONF_CHECK_INTERVAL, DEFAULT_CHECK_INTERVAL)): int,
                vol.Required(CONF_AUTO_ASSIST_ENABLED, default=current.get(CONF_AUTO_ASSIST_ENABLED, True)): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
