"""Repairs for Tado Auto-Assist integration."""

from __future__ import annotations

import inspect
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, ISSUE_LEGACY_ADDON_RUNNING

_SUPPORTS_CONFIG_ENTRY_ID = "config_entry_id" in inspect.signature(ir.async_create_issue).parameters


def create_legacy_addon_issue(hass: HomeAssistant, entry_id: str, slug: str) -> None:
    """Create a repair issue if legacy tado_aa add-on is still running."""
    kwargs: dict[str, Any] = {
        "is_fixable": False,
        "is_persistent": True,
        "severity": ir.IssueSeverity.WARNING,
        "translation_key": ISSUE_LEGACY_ADDON_RUNNING,
        "translation_placeholders": {"slug": slug},
    }
    if _SUPPORTS_CONFIG_ENTRY_ID:
        kwargs["config_entry_id"] = entry_id
    ir.async_create_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}", **kwargs)


def clear_legacy_addon_issue(hass: HomeAssistant, entry_id: str) -> None:
    """Clear legacy add-on repair issue."""
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE_LEGACY_ADDON_RUNNING}_{entry_id}")
