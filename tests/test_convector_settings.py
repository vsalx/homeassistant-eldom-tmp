"""Exercise native settings isolation and device readback with HA stubs."""
import importlib.util
import sys
import unittest
from types import SimpleNamespace, ModuleType
from unittest.mock import AsyncMock
from pathlib import Path
import test_convector_antifreeze as fixtures

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class SettingsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        fixtures.AntifreezeTests.setUp(self)
        for name, cls in (("select", "SelectEntity"), ("time", "TimeEntity")):
            mod = ModuleType("homeassistant.components." + name)
            setattr(mod, cls, type(cls, (), {}))
            sys.modules[mod.__name__] = mod
            self.addCleanup(sys.modules.pop, mod.__name__)
        for name in ("convector_settings", "select", "time"):
            spec = importlib.util.spec_from_file_location("antifreeze_test." + name, ROOT / (name + ".py"))
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            self.addCleanup(sys.modules.pop, spec.name)
            spec.loader.exec_module(mod)
        self.settings = sys.modules["antifreeze_test.convector_settings"]
        self.heater.async_get_setting = AsyncMock(return_value="off")
        self.heater.async_set_setting = AsyncMock()
        self.heater.async_delayed_start = AsyncMock()
        self.climate.last_update_success = True
        self.climate.async_request_refresh = AsyncMock()
        self.c = self.settings.SettingsCoordinator(None, self.climate, self.heater.id, "window")

    async def test_select_roundtrip_and_external_app_update(self):
        entity = sys.modules["antifreeze_test.select"].WindowSelect(self.c, self.heater)
        await self.c.async_refresh()
        self.assertEqual(entity.current_option, "off")
        self.heater.async_get_setting.return_value = "smart"
        await entity.async_select_option("smart")
        self.heater.async_set_setting.assert_awaited_once_with("window", "smart")
        self.assertEqual(entity.current_option, "smart")
        self.heater.async_get_setting.return_value = "on"
        await self.c.async_refresh()
        self.assertEqual(entity.current_option, "on")
        with self.assertRaises(ValueError):
            await entity.async_select_option("invalid")

    async def test_mismatch_and_read_failure_do_not_assume_success(self):
        self.heater.async_get_setting.return_value = "off"
        with self.assertRaises(self.error):
            await self.c.set_value("smart")
        self.assertEqual(self.c.data, "off")
        self.heater.async_get_setting.side_effect = ValueError("unsupported")
        with self.assertRaises(self.error):
            await self.c.set_value("on")
        self.assertFalse(self.c.last_update_success)
        self.assertTrue(self.climate.last_update_success)

    async def test_delay_uses_device_readback_and_refreshes_climate(self):
        from datetime import time
        self.c.setting = "delayed_start"
        entity = sys.modules["antifreeze_test.time"].DelayedStartTime(self.c, self.heater)
        self.heater.async_get_setting.return_value = time(7, 30)
        await entity.async_set_value(time(7, 30))
        self.heater.async_delayed_start.assert_awaited_once_with(time(7, 30))
        self.assertEqual(entity.native_value, time(7, 30))
        self.climate.async_request_refresh.assert_awaited_once()
        self.heater.async_get_setting.return_value = None
        with self.assertRaises(self.error):
            await entity.async_set_value(time(8, 0))
