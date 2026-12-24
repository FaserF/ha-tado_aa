"""Repairs for Tado Auto-Assist integration."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow

if TYPE_CHECKING:
    from homeassistant.data_entry_flow import FlowResult as RepairsFlowResult
else:
    RepairsFlowResult = Any
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, ISSUE_LEGACY_ADDON_RUNNING
from .migration import detect_legacy_tado_addon, stop_legacy_tado_addon

_SUPPORTS_CONFIG_ENTRY_ID = "config_entry_id" in inspect.signature(ir.async_create_issue).parameters


def create_legacy_addon_issue(hass: HomeAssistant, entry_id: str, slug: str) -> None:
    """Create a fixable repair issue if legacy tado_aa add-on is still running."""
    kwargs: dict[str, Any] = {
        "is_fixable": True,
        "is_persistent": True,
        "severity": ir.IssueSeverity.WARNING,
        "translation_key": ISSUE_LEGACY_ADDON_RUNNING,
        "translation_placeholders": {"slug": slug},
        "data": {"entry_id": entry_id, "slug": slug},
    }
    if _SUPPORTS_CONFIG_ENTRY_ID:
        kwargs["config_entry_id"] = entry_id
    ir.async_create_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}", **kwargs)


def clear_legacy_addon_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Clear legacy add-on repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}")


class LegacyAddonMigrationFlow(RepairsFlow):
    """Unified fix flow to import legacy tado_aa add-on accounts and stop the add-on."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Confirm migration options (import data & stop legacy add-on)."""
        if user_input is not None:
            entry_id = str((self.data or {}).get("entry_id", ""))
            slug = str((self.data or {}).get("slug", ""))
            import_data = bool(user_input.get("import_data", True))
            stop_addon = bool(user_input.get("stop_addon", True))

            session = async_get_clientsession(self.hass)
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if import_data and entry is not None:
                addon = await detect_legacy_tado_addon(session, self.hass)
                if addon.accounts:
                    accounts = [
                        {
                            "username": a.username,
                            "password": a.password,
                            "min_temp": a.min_temp,
                            "max_temp": a.max_temp,
                        }
                        for a in addon.accounts
                    ]
                    self.hass.config_entries.async_update_entry(
                        entry, options={**entry.options, "accounts": accounts}
                    )
                    self.hass.config_entries.async_schedule_reload(entry_id)

            if stop_addon and slug:
                await stop_legacy_tado_addon(session, slug)

            clear_legacy_addon_issue(self.hass, entry_id)
            return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("import_data", default=True): bool,
                    vol.Required("stop_addon", default=True): bool,
                }
            ),
            description_placeholders={"slug": str((self.data or {}).get("slug", ""))},
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create repair fix flow for Tado Auto-Assist."""
    return LegacyAddonMigrationFlow()
