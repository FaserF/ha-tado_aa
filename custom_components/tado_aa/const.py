"""Constants for Tado Auto-Assist integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "tado_aa"
NAME: Final = "Tado Auto-Assist"
VERSION: Final = "0.1.0"

CONF_USERNAME: Final = "username"
CONF_PASSWORD: Final = "password"
CONF_MIN_TEMP: Final = "min_temp"
CONF_MAX_TEMP: Final = "max_temp"
CONF_ENABLE_TEMP_LIMIT: Final = "enable_temp_limit"
CONF_CHECK_INTERVAL: Final = "check_interval"
CONF_AUTO_ASSIST_ENABLED: Final = "auto_assist_enabled"
CONF_MIGRATED_FROM_ADDON: Final = "migrated_from_addon"

DEFAULT_MIN_TEMP: Final = 5
DEFAULT_MAX_TEMP: Final = 25
DEFAULT_CHECK_INTERVAL: Final = 15

LEGACY_ADDON_SLUGS: Final[tuple[str, ...]] = (
    "605cee21_tado_aa",
    "edfe50eb_tado_aa",
    "local_tado_aa",
)

ISSUE_LEGACY_ADDON_RUNNING: Final = "legacy_addon_running"
