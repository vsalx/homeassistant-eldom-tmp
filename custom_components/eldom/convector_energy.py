"""Independent polling for the legacy convector's estimated daily energy."""

from datetime import timedelta
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .const import DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, DOMAIN
from .convector_statistics import IoTConvectorStatisticsImporter

_LOGGER = logging.getLogger(__name__)


def today_record(records, today):
    """Select today's dated record; an old record must never become today's zero."""
    return next((record for record in records or [] if record.date == today), None)


class IoTConvectorEnergyCoordinator(DataUpdateCoordinator):
    """Avoid adding a 26-second statistics scan to 30-second climate polling."""

    def __init__(self, hass, climate_coordinator, device_id):
        super().__init__(
            hass,
            _LOGGER,
            name=f"Eldom convector energy {device_id}",
            update_interval=timedelta(minutes=5),
        )
        self.climate_coordinator = climate_coordinator
        self.device_id = device_id
        self.statistics_importer = IoTConvectorStatisticsImporter(hass, device_id)

    async def _async_update_data(self):
        heater = (self.climate_coordinator.data or {}).get(
            DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {}
        ).get(self.device_id)
        if heater is None:
            raise UpdateFailed("Convector is unavailable")
        try:
            records = await heater.async_get_energy_statistics()
        except Exception as err:
            # Do not expose upstream responses, credentials, or pairing tokens.
            raise UpdateFailed("Unable to read convector energy statistics") from err

        try:
            await self.statistics_importer.async_import(records, heater.name)
        except Exception as err:
            # Recorder/storage failures must not disable the daily sensor or
            # climate controls. Retry next scan without exposing credentials.
            if self.statistics_importer.last_error is None:
                _LOGGER.warning("Unable to import Eldom hourly energy: %s", type(err).__name__)
            self.statistics_importer.last_error = type(err).__name__
        return records


class IoTConvectorEnergySensor(CoordinatorEntity, SensorEntity):
    """Daily estimated kWh, resetting when a new device calendar day appears."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:lightning-bolt"

    def __init__(self, coordinator, heater):
        super().__init__(coordinator)
        self._attr_unique_id = f"{heater.device_id}-estimated-daily-energy-sensor"
        self._attr_name = f"{heater.name}'s Estimated Daily Energy"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, heater.device_id)})

    @property
    def record(self):
        return today_record(self.coordinator.data, dt_util.now().date())

    @property
    def available(self):
        return super().available and self.record is not None

    @property
    def native_value(self):
        record = self.record
        return record.total_energy if record else None

    @property
    def extra_state_attributes(self):
        record = self.record
        return {
            "date": record.date.isoformat() if record else None,
            "estimated": True,
            "hourly_energy_kwh": list(record.hourly_energy) if record else [],
            "imported_statistic_id": self.coordinator.statistics_importer.statistic_id,
            "statistics_time_zone": self.coordinator.hass.config.time_zone,
            "statistics_skipped_dst_dates": self.coordinator.statistics_importer.skipped_dates,
            "statistics_import_error": self.coordinator.statistics_importer.last_error,
        }
