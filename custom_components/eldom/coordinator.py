"""The Eldom Coordinator."""

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN, DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM
from .convector_power import ConvectorPowerTracker
from .eldom_client import EldomClientWrapper

_LOGGER = logging.getLogger(__name__)


class EldomCoordinator(DataUpdateCoordinator):
    """Eldom coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        eldom_wrapper_client: EldomClientWrapper,
    ) -> None:
        """Initialize my coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.eldom_wrapper_client = eldom_wrapper_client
        self._power_trackers = {}

    async def _async_update_data(self) -> dict:
        """Fetch data from Eldom."""

        try:
            devices = await self.eldom_wrapper_client.get_devices()
        except Exception:
            self._power_trackers.clear()
            raise
        heaters = devices.get(DEVICE_TYPE_CONVECTOR_HEATER_IOT_ELDOM, {})
        self._power_trackers = {
            key: self._power_trackers.get(key, ConvectorPowerTracker())
            for key in heaters
        }
        for key, heater in heaters.items():
            self._power_trackers[key].update(heater)
        return devices
