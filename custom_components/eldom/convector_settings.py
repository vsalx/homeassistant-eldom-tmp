"""Independent, read-back native convector settings."""
import asyncio
from datetime import timedelta
import logging
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM


def settings_coordinator(hass, entry, data, heater, setting):
    key = (heater.id, setting)
    if key not in data.settings_coordinators:
        coordinator = SettingsCoordinator(hass, data.coordinator, heater.id, setting)
        data.settings_coordinators[key] = coordinator
        task = hass.async_create_task(coordinator.async_refresh())
        entry.async_on_unload(task.cancel)
    return data.settings_coordinators[key]


class SettingsCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, climate, device_id, setting):
        super().__init__(hass, logging.getLogger(__name__), name=f"Eldom {setting} {device_id}", update_interval=timedelta(seconds=30))
        self.climate = climate
        self.device_id = device_id
        self.setting = setting
        self.lock = asyncio.Lock()

    def heater(self):
        return self.climate.data[DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM][self.device_id]

    async def _async_update_data(self):
        try:
            async with self.lock:
                return await self.heater().async_get_setting(self.setting)
        except Exception as err:
            raise UpdateFailed(f"Unable to read {self.setting}") from err

    async def set_value(self, value):
        try:
            async with self.lock:
                await self.heater().async_set_setting(self.setting, value)
        except Exception as err:
            raise HomeAssistantError(f"Unable to change {self.setting}") from err
        await self.async_refresh()
        if not self.last_update_success or self.data != value:
            raise HomeAssistantError(f"Device did not confirm {self.setting}")


class SettingEntity(CoordinatorEntity):
    def __init__(self, coordinator, heater, name, icon):
        super().__init__(coordinator)
        self._attr_unique_id = f"{heater.device_id}-{coordinator.setting}"
        self._attr_name = f"{heater.name}'s {name}"
        self._attr_icon = icon
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, heater.device_id)})
