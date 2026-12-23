"""Recent consumption detected from counter increments, not relay state."""
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities([
        RecentConsumptionSensor(coordinator, heater)
        for heater in coordinator.data.get(DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}).values()
    ])


class RecentConsumptionSensor(CoordinatorEntity, BinarySensorEntity):
    _attr_icon = "mdi:lightning-bolt"

    def __init__(self, coordinator, heater):
        super().__init__(coordinator)
        self.device_id = heater.id
        self._attr_unique_id = f"{heater.device_id}-recent-energy-consumption"
        self._attr_name = f"{heater.name}'s Recent Energy Consumption"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, heater.device_id)})

    @property
    def heater(self):
        return (self.coordinator.data or {}).get(DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}).get(self.device_id)

    @property
    def is_on(self):
        return self.heater.recent_consumption if self.heater else None

    @property
    def available(self):
        return super().available and self.is_on is not None

    @property
    def extra_state_attributes(self):
        return {"interval_seconds": self.heater.counter_interval_seconds if self.heater else None,
                "meaning": "Energy counter increased since previous status sample"}
