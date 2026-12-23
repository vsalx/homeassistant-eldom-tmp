"""Platform for Eldom convector heater integration."""

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DEVICE_TYPE_CONVECTOR_HEATER_ELDOM,
    DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM,
    DEVICE_TYPE_MAPPING,
    DOMAIN,
    MANUFACTURER_NAME,
)
from .coordinator import EldomCoordinator
from .eldom_convector import EldomConvectorHeater, IoTEldomConvectorHeater
from .models import EldomData
from .convector_antifreeze import get_antifreeze_coordinator
from .convector_settings import settings_coordinator

PRESET_ANTIFREEZE_OFF = "Antifreeze off"
PRESET_ANTIFREEZE_ON = "Antifreeze on"

# The stock thermostat has independent preset and fan-mode dropdowns.
# Use explicit labels so the reused fan-mode control identifies window policy.
WINDOW_MODES = {"Window off": "off", "Window on": "on", "Window smart": "smart"}

SUPPORT_FLAGS_CLIMATE = (
    ClimateEntityFeature.TARGET_TEMPERATURE
    | ClimateEntityFeature.TURN_ON
    | ClimateEntityFeature.TURN_OFF
)

TEMP_UNIT = UnitOfTemperature.CELSIUS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Eldom convector heater setup."""

    eldom_data: EldomData = hass.data[DOMAIN][entry.entry_id]

    await eldom_data.coordinator.async_config_entry_first_refresh()

    async_add_entities(
        EldomConvectorHeaterEntity(convector_heater, eldom_data.coordinator)
        for convector_heater in eldom_data.coordinator.data.get(
            DEVICE_TYPE_CONVECTOR_HEATER_ELDOM
        ).values()
    )

    async_add_entities(
        IoTEldomConvectorHeaterEntity(
            convector_heater,
            eldom_data.coordinator,
            get_antifreeze_coordinator(hass, entry, eldom_data, convector_heater),
            settings_coordinator(hass, entry, eldom_data, convector_heater, "window"),
        )
        for convector_heater in eldom_data.coordinator.data.get(
            DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM
        ).values()
    )


class EldomConvectorHeaterEntity(ClimateEntity, CoordinatorEntity):
    """Representation of an Eldom convector heater.

    The CoordinatorEntity class provides:
        should_poll
        async_update
        async_added_to_hass
        available
    """

    def __init__(
        self, convector_heater: EldomConvectorHeater, coordinator: EldomCoordinator
    ) -> None:
        """Initialize an Eldom convector heater."""
        super().__init__(coordinator)

        self._convector_heater = convector_heater

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information about this convector heater."""
        return DeviceInfo(
            name=self._convector_heater.name,
            identifiers={(DOMAIN, self._convector_heater.device_id)},
            manufacturer=MANUFACTURER_NAME,
            model=DEVICE_TYPE_MAPPING.get(self._convector_heater.type),
            sw_version=str(self._convector_heater.software_version),
            hw_version=str(self._convector_heater.hardware_version),
        )

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._convector_heater.device_id

    @property
    def name(self) -> str:
        """Return the name of the convector heater."""
        return self._convector_heater.name

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Return the list of supported features."""
        return SUPPORT_FLAGS_CLIMATE

    @property
    def temperature_unit(self) -> str:
        """Return the unit of measurement."""
        return TEMP_UNIT

    @property
    def max_temp(self) -> float:
        """Return the maximum temperature."""
        return self._convector_heater.max_temperature

    @property
    def min_temp(self) -> float:
        """Return the minimum temperature."""
        return self._convector_heater.min_temperature

    @property
    def current_temperature(self) -> float | None:
        """Return the current temperature."""
        return self._convector_heater.current_temperature

    @property
    def target_temperature(self) -> float | None:
        """Return the temperature we try to reach."""
        return self._convector_heater.target_temperature

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return current operation ie. Off or Heating."""
        return self._convector_heater.current_operation

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """Return the list of available operation modes."""
        return self._convector_heater.operation_modes

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the convector heater on."""
        await self._convector_heater.turn_on()
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the convector heater off."""
        await self._convector_heater.turn_off()
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target operation mode."""
        try:
            await self._convector_heater.set_operation_mode(hvac_mode)
            self.schedule_update_ha_state()
            await self.coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Error while setting operation mode: %s", e)
            raise HomeAssistantError("Error while setting operation mode") from e

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        temperature = kwargs.get("temperature")
        await self._convector_heater.set_temperature(temperature)
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._convector_heater = self.coordinator.data.get(
            self._convector_heater.type
        ).get(self._convector_heater.id)

        self.async_write_ha_state()


class IoTEldomConvectorHeaterEntity(ClimateEntity, CoordinatorEntity):
    """Representation of an Eldom convector heater.

    The CoordinatorEntity class provides:
        should_poll
        async_update
        async_added_to_hass
        available
    """

    def __init__(
        self, convector_heater: IoTEldomConvectorHeater, coordinator: EldomCoordinator,
        antifreeze_coordinator, window_coordinator=None,
    ) -> None:
        """Initialize an Eldom convector heater."""
        super().__init__(coordinator)

        self._convector_heater = convector_heater
        self._antifreeze_coordinator = antifreeze_coordinator
        self._window_coordinator = window_coordinator

    async def async_added_to_hass(self) -> None:
        """Update the native preset when protection changes via switch or app."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._antifreeze_coordinator.async_add_listener(self.async_write_ha_state)
        )

        if self._window_coordinator is not None:
            self.async_on_remove(
                self._window_coordinator.async_add_listener(self.async_write_ha_state)
            )

    @property
    def fan_modes(self) -> list[str]:
        """Window policy choices exposed through the stock fan-mode dropdown."""
        return list(WINDOW_MODES) if self._window_coordinator is not None else []

    @property
    def fan_mode(self) -> str | None:
        coordinator = self._window_coordinator
        if coordinator is None or not coordinator.last_update_success:
            return None
        return next((label for label, value in WINDOW_MODES.items()
                     if value == coordinator.data), None)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Route this compatibility control only to native window detection."""
        if self._window_coordinator is None or fan_mode not in WINDOW_MODES:
            raise HomeAssistantError("Unsupported window mode")
        await self._window_coordinator.set_value(WINDOW_MODES[fan_mode])
        self.async_write_ha_state()

    @property
    def preset_modes(self) -> list[str]:
        """Independent antifreeze choices for the built-in card's Features UI."""
        return [PRESET_ANTIFREEZE_OFF, PRESET_ANTIFREEZE_ON]

    @property
    def preset_mode(self) -> str | None:
        """Read protection without conflating it with Off/Heat or setpoint."""
        coordinator = self._antifreeze_coordinator
        if not coordinator.last_update_success or coordinator.data is None:
            return None
        return PRESET_ANTIFREEZE_ON if coordinator.data else PRESET_ANTIFREEZE_OFF

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Change only native protection; HVAC mode and temperature are untouched."""
        if preset_mode not in self.preset_modes:
            raise HomeAssistantError("Unsupported antifreeze preset")
        await self._antifreeze_coordinator.async_set_enabled(
            preset_mode == PRESET_ANTIFREEZE_ON
        )
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return False if the heater is offline."""
        return super().available and self._convector_heater.available

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information about this convector heater."""
        return DeviceInfo(
            name=self._convector_heater.name,
            identifiers={(DOMAIN, self._convector_heater.device_id)},
            manufacturer=MANUFACTURER_NAME,
            model=DEVICE_TYPE_MAPPING.get(self._convector_heater.type),
        )

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._convector_heater.device_id

    @property
    def name(self) -> str:
        """Return the name of the convector heater."""
        return self._convector_heater.name

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Return the list of supported features."""
        features = SUPPORT_FLAGS_CLIMATE | ClimateEntityFeature.PRESET_MODE
        if self._window_coordinator is not None:
            features |= ClimateEntityFeature.FAN_MODE
        return features

    @property
    def temperature_unit(self) -> str:
        """Return the unit of measurement."""
        return TEMP_UNIT

    @property
    def max_temp(self) -> float:
        """Return the maximum temperature."""
        return self._convector_heater.max_temperature

    @property
    def min_temp(self) -> float:
        """Return the minimum temperature."""
        return self._convector_heater.min_temperature

    @property
    def current_temperature(self) -> float | None:
        """Return the current temperature."""
        return self._convector_heater.current_temperature

    @property
    def target_temperature(self) -> float | None:
        """Return the temperature we try to reach."""
        return self._convector_heater.target_temperature

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return current operation ie. Off or Heating."""
        return self._convector_heater.current_operation

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """Return the list of available operation modes."""
        return self._convector_heater.operation_modes

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the convector heater on."""
        await self._convector_heater.turn_on()
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the convector heater off."""
        await self._convector_heater.turn_off()
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target operation mode."""
        try:
            await self._convector_heater.set_operation_mode(hvac_mode)
            self.schedule_update_ha_state()
            await self.coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Error while setting operation mode: %s", e)
            raise HomeAssistantError("Error while setting operation mode") from e

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        temperature = kwargs.get("temperature")
        await self._convector_heater.set_temperature(temperature)
        self.schedule_update_ha_state()
        await self.coordinator.async_request_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._convector_heater = self.coordinator.data.get(
            self._convector_heater.type
        ).get(self._convector_heater.id)

        self.async_write_ha_state()

