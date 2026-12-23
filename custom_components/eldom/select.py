"""Native window detection selector."""
from homeassistant.components.select import SelectEntity
from .const import DOMAIN, DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM
from .convector_settings import SettingEntity, settings_coordinator


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        WindowSelect(settings_coordinator(hass, entry, data, heater, "window"), heater)
        for heater in data.coordinator.data.get(DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}).values()
    ])


class WindowSelect(SettingEntity, SelectEntity):
    _attr_options = ["off", "on", "smart"]

    def __init__(self, coordinator, heater):
        super().__init__(coordinator, heater, "Open Window Mode", "mdi:window-open")

    @property
    def current_option(self):
        return self.coordinator.data

    async def async_select_option(self, option):
        if option not in self._attr_options:
            raise ValueError("Invalid window mode")
        await self.coordinator.set_value(option)
