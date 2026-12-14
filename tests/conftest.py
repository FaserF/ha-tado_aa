"""Pytest config for Tado Auto-Assist."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import MagicMock

if "homeassistant" not in sys.modules:
    try:
        import homeassistant  # noqa: F401
    except ImportError:
        for mod_name in (
            "homeassistant",
            "homeassistant.components",
            "homeassistant.components.sensor",
            "homeassistant.components.switch",
            "homeassistant.components.button",
            "homeassistant.components.repairs",
            "homeassistant.config_entries",
            "homeassistant.const",
            "homeassistant.core",
            "homeassistant.helpers",
            "homeassistant.helpers.aiohttp_client",
            "homeassistant.helpers.device_registry",
            "homeassistant.helpers.entity_platform",
            "homeassistant.helpers.issue_registry",
            "homeassistant.helpers.update_coordinator",
            "voluptuous",
        ):
            mod = ModuleType(mod_name)
            mod.__getattr__ = lambda _name: MagicMock()  # type: ignore[method-assign]
            sys.modules[mod_name] = mod
