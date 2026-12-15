"""Switch platform for Tado Auto-Assist."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_AUTO_ASSIST_ENABLED, CONF_ENABLE_TEMP_LIMIT, DOMAIN, NAME, VERSION
from .coordinator import TadoAACoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Auto-Assist switches."""
    coordinator: TadoAACoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            TadoAASwitch(
                coordinator, CONF_AUTO_ASSIST_ENABLED, "auto_assist", "mdi:home-automation"
            ),
            TadoAASwitch(
                coordinator, CONF_ENABLE_TEMP_LIMIT, "temp_limit", "mdi:thermometer-alert"
            ),
        ]
    )


class TadoAASwitch(CoordinatorEntity[TadoAACoordinator], SwitchEntity):
    """Tado Auto-Assist toggle switch."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoAACoordinator, conf_key: str, translation_key: str, icon: str
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self._conf_key = conf_key
        self._attr_translation_key = translation_key
        self._attr_icon = icon
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=NAME,
            manufacturer="FaserF",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def is_on(self) -> bool:
        """Return switch state."""
        return bool(
            self.coordinator.entry.options.get(
                self._conf_key, self.coordinator.entry.data.get(self._conf_key, True)
            )
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on option."""
        self.hass.config_entries.async_update_entry(
            self.coordinator.entry,
            options={**self.coordinator.entry.options, self._conf_key: True},
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off option."""
        self.hass.config_entries.async_update_entry(
            self.coordinator.entry,
            options={**self.coordinator.entry.options, self._conf_key: False},
        )
