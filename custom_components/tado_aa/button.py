"""Button platform for Tado Auto-Assist."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up Tado Auto-Assist buttons."""
    coordinator: TadoAACoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TadoAACheckNowButton(coordinator)])


class TadoAACheckNowButton(CoordinatorEntity[TadoAACoordinator], ButtonEntity):
    """Trigger immediate Tado Auto-Assist check."""

    _attr_has_entity_name = True
    _attr_translation_key = "check_now"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: TadoAACoordinator) -> None:
        """Initialize button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_check_now"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=NAME,
            manufacturer="FaserF",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def suggested_object_id(self) -> str | None:
        """Return stable ASCII object ID slug independent of localized label."""
        return "check_now"

    async def async_press(self) -> None:
        """Run immediate refresh."""
        await self.coordinator.async_request_refresh()
