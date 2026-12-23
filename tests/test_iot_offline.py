"""Exercise the upstream offline handling against real client wrappers and HA stubs."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import aiohttp

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class OfflineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        names = ["offline_test", "homeassistant", "homeassistant.components", "homeassistant.components.climate", "homeassistant.components.water_heater", "homeassistant.const"]
        modules = {name: ModuleType(name) for name in names}
        for mod in modules.values():
            mod.__path__ = []
        modules["homeassistant.components.climate"].HVACMode = type("HVACMode", (), {"OFF": "off", "HEAT": "heat"})
        for state in ("ECO", "ELECTRIC", "HIGH_DEMAND", "PERFORMANCE"):
            setattr(modules["homeassistant.components.water_heater"], "STATE_" + state, state.lower())
        modules["homeassistant.const"].STATE_OFF = "off"
        stack = patch.dict(sys.modules, modules)
        stack.start()
        self.addCleanup(stack.stop)
        for name in ("const", "eldom_boiler", "eldom_convector", "eldom_client"):
            spec = importlib.util.spec_from_file_location(f"offline_test.{name}", ROOT / f"{name}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        self.module = mod
        self.wrapper = mod.EldomClientWrapper.__new__(mod.EldomClientWrapper)
        self.wrapper.api = mod.IOT_ELDOM_API
        self.devices = [SimpleNamespace(uuid="offline", model="HTRCNV"), SimpleNamespace(uuid="other", model="HTRCNV"), SimpleNamespace(uuid="boiler", model="BLR2T")]
        self.details = SimpleNamespace(T="135", TSet="130", Operation="18", TotPower1="100", TotPower2="20", DT="1000")
        self.status = AsyncMock(side_effect=[self.error(406), self.details])
        self.boiler = AsyncMock(side_effect=self.error(406))
        self.wrapper.iot_eldom_client = SimpleNamespace(get_devices=AsyncMock(return_value=self.devices), convector_heater=SimpleNamespace(get_convector_heater_status=self.status), flat_boiler=SimpleNamespace(get_flat_boiler_status=self.boiler))

    @staticmethod
    def error(code):
        return aiohttp.ClientResponseError(SimpleNamespace(real_url="https://example.invalid"), (), status=code)

    async def test_one_offline_device_does_not_break_other_devices_and_recovers(self):
        heaters, boilers = await self.wrapper._fetch_iot_eldom_data()
        self.assertFalse(heaters["offline"].available)
        self.assertIsNone(heaters["offline"].current_operation)
        self.assertIsNone(heaters["offline"].day_energy_consumption)
        self.assertFalse(boilers["boiler"].available)
        self.assertIsNone(boilers["boiler"].heater_enabled)
        self.assertTrue(heaters["other"].available)
        self.assertEqual(heaters["other"].current_operation, "heat")
        self.assertEqual(heaters["other"].day_energy_consumption, 100)
        self.status.side_effect = None
        self.status.return_value = self.details
        self.boiler.side_effect = None
        self.boiler.return_value = SimpleNamespace(Heater="1", Tin="70", Tout="60", BoilerMode="2")
        heaters, boilers = await self.wrapper._fetch_iot_eldom_data()
        self.assertTrue(heaters["offline"].available)
        self.assertTrue(boilers["boiler"].heater_enabled)

    async def test_auth_failures_surface_and_timeout_is_offline(self):
        for code in (401, 403, 500):
            with self.assertRaises(aiohttp.ClientResponseError):
                await self.wrapper._get_iot_device_status(AsyncMock(side_effect=self.error(code)), self.devices[0])
        self.assertIsNone(await self.wrapper._get_iot_device_status(AsyncMock(side_effect=TimeoutError()), self.devices[0]))

    async def test_optional_counter_is_unavailable_without_affecting_climate(self):
        self.details.TotPower1 = None
        self.details.TotPower2 = "invalid"
        heaters, _ = await self.wrapper._fetch_iot_eldom_data()
        self.assertTrue(heaters["other"].available)
        self.assertIsNone(heaters["other"].day_energy_consumption)
        self.assertIsNone(heaters["other"].night_energy_consumption)
