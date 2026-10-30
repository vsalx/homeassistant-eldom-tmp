"""Persist legacy device intervals and import HA external hourly statistics."""

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.const import UnitOfEnergy
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify
from homeassistant.util.unit_conversion import EnergyConverter

from .const import DOMAIN
from .energy_history import completed_hours, merge_history


class IoTConvectorStatisticsImporter:
    """Keep a per-device interval ledger; never add deltas twice on a retry."""

    def __init__(self, hass, device_id):
        self.hass = hass
        self.statistic_id = f"{DOMAIN}:{slugify(device_id)}_imported_energy"
        self.store = Store(hass, 1, f"{DOMAIN}.energy_history.{slugify(device_id)}")
        self._loaded = False
        self._replay = True
        self._hours = {}
        self._anchors = []
        self._zone_name = None
        self.skipped_dates = []
        self.last_error = None

    async def async_import(self, records, name):
        """Import completed hours while leaving current-hour values provisional."""
        if "recorder" not in self.hass.config.components:
            self.last_error = "Recorder is not enabled"
            return
        if not self._loaded:
            saved = await self.store.async_load()
            if saved:
                self._hours = saved["hours"]
                self._anchors = saved["anchors"]
                self._zone_name = saved["time_zone"]
            self._loaded = True
        zone_name = self.hass.config.time_zone
        if self._zone_name is not None and self._zone_name != zone_name:
            raise ValueError("HA timezone changed; review the existing imported history first")
        zone = dt_util.get_time_zone(zone_name)
        if zone is None:
            raise ValueError("Invalid HA timezone")
        incoming, self.skipped_dates = completed_hours(records, zone, dt_util.utcnow())
        hours, anchors, rows = merge_history(
            self._hours, incoming, self._anchors, replay=self._replay
        )
        if rows:
            metadata = {
                "mean_type": StatisticMeanType.NONE,
                "has_sum": True,
                "name": f"{name} Eldom Imported Energy",
                "source": DOMAIN,
                "statistic_id": self.statistic_id,
                "unit_class": EnergyConverter.UNIT_CLASS,
                "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
            }
            # The recorder upserts by statistic_id and start timestamp. It is
            # the only DB writer; do not alter internal recorder tables/files.
            async_add_external_statistics(self.hass, metadata, rows)
            await self.store.async_save({
                "hours": hours,
                "anchors": anchors,
                "time_zone": zone_name,
            })
            self._hours = hours
            self._anchors = anchors
            self._zone_name = zone_name
            self._replay = False
        self.last_error = None
