"""Sensor platform for Tado Auto-Assist."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME, VERSION
from .coordinator import TadoAACoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Auto-Assist sensors."""
    coordinator: TadoAACoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            TadoAASensor(coordinator, "presence", "mdi:home-account"),
            TadoAASensor(coordinator, "open_windows", "mdi:window-open-variant"),
            TadoAASensor(coordinator, "zones_count", "mdi:thermostat"),
        ]
    )


class TadoAASensor(CoordinatorEntity[TadoAACoordinator], SensorEntity):
    """Tado Auto-Assist status sensor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoAACoordinator, key: str, icon: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._key = key
        self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=NAME,
            manufacturer="FaserF",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> str | int | None:
        """Return sensor value."""
        return (self.coordinator.data or {}).get(self._key)
