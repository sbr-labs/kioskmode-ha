from __future__ import annotations

from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class KioskEntity(CoordinatorEntity):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.host)},
            name="Kiosk Mode",
            manufacturer="Kiosk Mode",
            model="Tablet Kiosk Camera",
            configuration_url=f"http://{coordinator.host}:2323/",
        )

    def unique_id_for(self, legacy_unique_id: str) -> str:
        """Original unique ID for the legacy entry, per-device ID otherwise."""
        return f"{self.coordinator.unique_id_prefix}{legacy_unique_id}"

    @property
    def _data(self) -> dict:
        return self.coordinator.data or {}
