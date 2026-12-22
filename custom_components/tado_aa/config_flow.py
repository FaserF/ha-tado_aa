"""Config flow for Tado Auto-Assist (multi-account + official Tado + MFA/2FA)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .config_flow_base import (
    BaseConfigFlow,
    BaseOptionsFlow,
    build_boolean_selector,
    build_number_selector,
    build_password_selector,
)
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
from .coordinator import create_tado_client
from .migration import detect_legacy_tado_addon, stop_legacy_tado_addon


def _check_tado_mfa_sync(username: str, password: str, token_file: str) -> tuple[str, str]:
    """Initialize PyTado and check if Email/Device MFA verification is required."""
    client = create_tado_client(username, password, token_file)
    if (
        hasattr(client, "device_activation_status")
        and client.device_activation_status() == "PENDING"
    ):
        res = client.device_verification_url()
        url = f"{res[0]}?user_code={res[1]}" if isinstance(res, tuple) else str(res)
        return "PENDING", url
    return "COMPLETED", ""


def _complete_tado_mfa_sync(username: str, password: str, token_file: str) -> bool:
    """Complete PyTado OAuth2 device activation after user approves Email/Browser 2FA."""
    client = create_tado_client(username, password, token_file)
    if hasattr(client, "device_activation"):
        client.device_activation()
    return True


class TadoAAConfigFlow(BaseConfigFlow, domain=DOMAIN):
    """Handle config flow for Tado Auto-Assist."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._pending_data: dict[str, Any] = {}
        self._mfa_queue: list[dict[str, Any]] = []
        self._mfa_url: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle initial setup with automatic add-on & official Tado detection."""
        session = async_get_clientsession(self.hass)
        addon = await detect_legacy_tado_addon(session, self.hass)

        if user_input is not None:
            username = str(user_input[CONF_USERNAME]).strip()
            await self.async_set_unique_id(username.lower())
            self._abort_if_unique_id_configured()

            accounts: list[dict[str, Any]] = [
                {
                    CONF_USERNAME: username,
                    CONF_PASSWORD: user_input[CONF_PASSWORD],
                    CONF_MIN_TEMP: user_input[CONF_MIN_TEMP],
                    CONF_MAX_TEMP: user_input[CONF_MAX_TEMP],
                }
            ]
            # Automatically include any additional accounts from legacy tado_aa add-on / official tado
            for extra in addon.accounts:
                if extra.username.lower() != username.lower():
                    accounts.append(
                        {
                            CONF_USERNAME: extra.username,
                            CONF_PASSWORD: extra.password,
                            CONF_MIN_TEMP: extra.min_temp,
                            CONF_MAX_TEMP: extra.max_temp,
                        }
                    )

            migrated = False
            if addon.found:
                migrated = True
                if addon.running and addon.slug:
                    await stop_legacy_tado_addon(session, addon.slug)

            self._pending_data = {
                **user_input,
                CONF_USERNAME: username,
                "accounts": accounts,
                CONF_MIGRATED_FROM_ADDON: migrated,
            }
            self._mfa_queue = list(accounts)
            return await self._advance_mfa_or_create()

        first = addon.accounts[0] if addon.accounts else None
        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=first.username if first else ""): str,
                vol.Required(
                    CONF_PASSWORD, default=first.password if first else ""
                ): build_password_selector(),
                vol.Required(
                    CONF_MIN_TEMP, default=int(first.min_temp if first else DEFAULT_MIN_TEMP)
                ): build_number_selector(5, 25, unit="°C"),
                vol.Required(
                    CONF_MAX_TEMP, default=int(first.max_temp if first else DEFAULT_MAX_TEMP)
                ): build_number_selector(10, 35, unit="°C"),
                vol.Required(CONF_ENABLE_TEMP_LIMIT, default=True): build_boolean_selector(),
                vol.Required(
                    CONF_CHECK_INTERVAL, default=DEFAULT_CHECK_INTERVAL
                ): build_number_selector(10, 3600, step=10, unit="s"),
                vol.Required(CONF_AUTO_ASSIST_ENABLED, default=True): bool,
            }
        )
        summary = (
            f"Detected {len(addon.accounts)} account(s)"
            + (f" from legacy add-on ({addon.slug})" if addon.found else "")
            + (" + official Tado integration" if addon.official_tado_found else "")
            + ". All accounts will be imported automatically."
            if addon.accounts
            else "Enter your Tado account credentials and temperature limits."
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            description_placeholders={"migration_status": summary},
        )

    async def _advance_mfa_or_create(self) -> ConfigFlowResult:
        while self._mfa_queue:
            acct = self._mfa_queue[0]
            token_file = self.hass.config.path(f".tado_aa_setup_{acct[CONF_USERNAME]}_token")
            try:
                status, url = await self.hass.async_add_executor_job(
                    _check_tado_mfa_sync,
                    acct[CONF_USERNAME],
                    acct[CONF_PASSWORD],
                    token_file,
                )
            except Exception:
                status, url = "COMPLETED", ""
            if status == "PENDING":
                self._mfa_url = url
                return await self.async_step_mfa()
            self._mfa_queue.pop(0)
        return await self.async_finish_with_privacy(
            title=f"Tado Auto-Assist ({len(self._pending_data.get('accounts', []))} account(s))",
            data=self._pending_data,
        )

    async def async_step_mfa(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle Email/Device 2FA verification for the current Tado account."""
        acct = self._mfa_queue[0]
        errors: dict[str, str] = {}
        if user_input is not None:
            token_file = self.hass.config.path(f".tado_aa_setup_{acct[CONF_USERNAME]}_token")
            try:
                await self.hass.async_add_executor_job(
                    _complete_tado_mfa_sync,
                    acct[CONF_USERNAME],
                    acct[CONF_PASSWORD],
                    token_file,
                )
                self._mfa_queue.pop(0)
                return await self._advance_mfa_or_create()
            except Exception:
                errors["base"] = "mfa_pending"

        return self.async_show_form(
            step_id="mfa",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={
                "username": acct[CONF_USERNAME],
                "verification_url": self._mfa_url,
            },
        )

    async def async_step_hassio(self, discovery_info: Any) -> ConfigFlowResult:
        """Handle Supervisor add-on discovery for automatic zero-touch migration."""
        session = async_get_clientsession(self.hass)
        addon = await detect_legacy_tado_addon(session, self.hass)
        if not addon.accounts:
            return self.async_abort(reason="no_accounts_found")

        first = addon.accounts[0]
        await self.async_set_unique_id(first.username.lower())
        self._abort_if_unique_id_configured()

        accounts = [
            {
                CONF_USERNAME: a.username,
                CONF_PASSWORD: a.password,
                CONF_MIN_TEMP: a.min_temp,
                CONF_MAX_TEMP: a.max_temp,
            }
            for a in addon.accounts
        ]
        if addon.running and addon.slug:
            await stop_legacy_tado_addon(session, addon.slug)

        self._pending_data = {
            CONF_USERNAME: first.username,
            CONF_PASSWORD: first.password,
            CONF_MIN_TEMP: first.min_temp,
            CONF_MAX_TEMP: first.max_temp,
            CONF_ENABLE_TEMP_LIMIT: True,
            CONF_CHECK_INTERVAL: DEFAULT_CHECK_INTERVAL,
            CONF_AUTO_ASSIST_ENABLED: True,
            "accounts": accounts,
            CONF_MIGRATED_FROM_ADDON: True,
        }
        self._mfa_queue = list(accounts)
        return await self._advance_mfa_or_create()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return options flow."""
        return TadoAAOptionsFlow()


class TadoAAOptionsFlow(BaseOptionsFlow):
    """Handle Tado Auto-Assist options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage Tado Auto-Assist options."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self.async_create_entry(
                title="", data={**self.config_entry.options, **user_input}
            )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MIN_TEMP, default=current.get(CONF_MIN_TEMP, DEFAULT_MIN_TEMP)
                ): int,
                vol.Required(
                    CONF_MAX_TEMP, default=current.get(CONF_MAX_TEMP, DEFAULT_MAX_TEMP)
                ): int,
                vol.Required(
                    CONF_ENABLE_TEMP_LIMIT, default=current.get(CONF_ENABLE_TEMP_LIMIT, True)
                ): bool,
                vol.Required(
                    CONF_CHECK_INTERVAL,
                    default=current.get(CONF_CHECK_INTERVAL, DEFAULT_CHECK_INTERVAL),
                ): int,
                vol.Required(
                    CONF_AUTO_ASSIST_ENABLED, default=current.get(CONF_AUTO_ASSIST_ENABLED, True)
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
