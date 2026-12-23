"""Pytest config for Tado Auto-Assist."""

from __future__ import annotations

import importlib.machinery
import sys
from types import ModuleType
from unittest.mock import MagicMock


class _MockEntity:
    def __init__(self, *args, **kwargs) -> None:
        pass


class _MockCoordinatorEntity(_MockEntity):
    def __init__(self, coordinator, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.coordinator = coordinator

    def __class_getitem__(cls, _item):
        return cls


class _MockDataUpdateCoordinator:
    def __init__(self, *args, **kwargs) -> None:
        self.hass = args[0] if args else kwargs.get("hass")
        self.data = None

    def __class_getitem__(cls, _item):
        return cls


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
            "homeassistant.components.http",
            "homeassistant.components.repairs",
            "homeassistant.components.frontend",
            "homeassistant.config_entries",
            "homeassistant.const",
            "homeassistant.core",
            "homeassistant.helpers",
            "homeassistant.helpers.aiohttp_client",
            "homeassistant.helpers.device_registry",
            "homeassistant.helpers.entity_platform",
            "homeassistant.helpers.issue_registry",
            "homeassistant.helpers.update_coordinator",
            "homeassistant.util",
            "homeassistant.util.hass_dict",
            "voluptuous",
        ):
            mod = ModuleType(mod_name)
            mod.__spec__ = importlib.machinery.ModuleSpec(
                mod_name, None, is_package=True
            )
            mod.__path__ = []
            mod.__getattr__ = lambda _name: MagicMock()  # type: ignore[method-assign]
            sys.modules[mod_name] = mod
        sys.modules["homeassistant.components.sensor"].SensorEntity = _MockEntity  # type: ignore[attr-defined]
        sys.modules["homeassistant.components.switch"].SwitchEntity = _MockEntity  # type: ignore[attr-defined]
        sys.modules["homeassistant.components.button"].ButtonEntity = _MockEntity  # type: ignore[attr-defined]
        sys.modules["homeassistant.components.repairs"].RepairsFlow = type(
            "RepairsFlow", (), {}
        )  # type: ignore[attr-defined]
        sys.modules["homeassistant.helpers.device_registry"].DeviceInfo = dict  # type: ignore[attr-defined]
        sys.modules[
            "homeassistant.helpers.update_coordinator"
        ].CoordinatorEntity = _MockCoordinatorEntity  # type: ignore[attr-defined]
        sys.modules[
            "homeassistant.helpers.update_coordinator"
        ].DataUpdateCoordinator = _MockDataUpdateCoordinator  # type: ignore[attr-defined]
        sys.modules[
            "homeassistant.helpers.update_coordinator"
        ].UpdateFailed = type("UpdateFailed", (Exception,), {})  # type: ignore[attr-defined]
