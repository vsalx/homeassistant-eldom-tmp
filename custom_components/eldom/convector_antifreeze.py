"""Independent native antifreeze setting and control for IoT convectors."""

import asyncio
from datetime import timedelta
import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, DOMAIN

_LOGGER = logging.getLogger(__name__)


def get_antifreeze_coordinator(hass, entry, eldom_data, heater):
    """Share one polling/readback source between climate presets and switch."""
    coordinator = eldom_data.antifreeze_coordinators.get(heater.id)
    if coordinator is None:
        coordinator = IoTConvectorAntifreezeCoordinator(
            hass, eldom_data.coordinator, heater.id
        )
        eldom_data.antifreeze_coordinators[heater.id] = coordinator
        task = hass.async_create_task(coordinator.async_refresh())
        entry.async_on_unload(task.cancel)
    return coordinator


class IoTConvectorAntifreezeCoordinator(DataUpdateCoordinator):
    """An unavailable setting must not interrupt climate or energy polling."""

    def __init__(self, hass, climate_coordinator, device_id):
        super().__init__(
            hass, _LOGGER,
            name=f"Eldom antifreeze {device_id}",
            update_interval=timedelta(seconds=30),
        )
        self.climate_coordinator = climate_coordinator
        self.device_id = device_id
        self._command_lock = asyncio.Lock()

    def _heater(self):
        heater = (self.climate_coordinator.data or {}).get(
            DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}
        ).get(self.device_id)
        if heater is None:
            raise ValueError("Convector unavailable")
        return heater

    async def _async_update_data(self):
        try:
            async with self._command_lock:
                return await self._heater().async_get_antifreeze_enabled()
        except Exception as err:
            raise UpdateFailed("Unable to read antifreeze protection") from err

    async def async_set_enabled(self, enabled):
        try:
            async with self._command_lock:
                await self._heater().async_set_antifreeze_enabled(enabled)
        except Exception as err:
            raise HomeAssistantError("Unable to change antifreeze protection") from err
        # Read back the device setting instead of assuming the write applied.
        await self.async_refresh()


class IoTConvectorAntifreezeSwitch(CoordinatorEntity, SwitchEntity):
    """Enable or disable the same frost-protection option as the ELDOM app."""

    _attr_icon = "mdi:snowflake"

    def __init__(self, coordinator, heater):
        super().__init__(coordinator)
        self._attr_unique_id = f"{heater.device_id}-antifreeze-protection-switch"
        self._attr_name = f"{heater.name}'s Antifreeze Protection"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, heater.device_id)})

    @property
    def available(self):
        return super().available and self.coordinator.data is not None

    @property
    def is_on(self):
        return self.coordinator.data

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_enabled(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_enabled(False)
