"""Schedule the native delayed start using the heater's own clock."""
from homeassistant.components.time import TimeEntity
from homeassistant.exceptions import HomeAssistantError
from .const import DOMAIN, DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM
from .convector_settings import SettingEntity, settings_coordinator


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        DelayedStartTime(settings_coordinator(hass, entry, data, heater, "delayed_start"), heater)
        for heater in data.coordinator.data.get(DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}).values()
    ])


class DelayedStartTime(SettingEntity, TimeEntity):
    def __init__(self, coordinator, heater):
        super().__init__(coordinator, heater, "Delayed Start", "mdi:clock-start")

    @property
    def native_value(self):
        return self.coordinator.data

    async def async_set_value(self, value):
        try:
            async with self.coordinator.lock:
                await self.coordinator.heater().async_delayed_start(value)
        except Exception as err:
            raise HomeAssistantError("Unable to schedule delayed start") from err
        await self.coordinator.async_refresh()
        await self.coordinator.climate.async_request_refresh()
        if not self.coordinator.last_update_success or self.coordinator.data != value.replace(second=0, microsecond=0):
            raise HomeAssistantError("Device did not confirm delayed start")
