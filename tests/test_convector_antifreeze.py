"""Exercise actual switch/coordinator code with minimal HA API stubs."""

import importlib.util
import asyncio
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class AntifreezeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        modules = {}
        for name in ("homeassistant", "homeassistant.components",
                     "homeassistant.components.switch", "homeassistant.exceptions",
                     "homeassistant.helpers", "homeassistant.helpers.device_registry",
                     "homeassistant.helpers.update_coordinator", "antifreeze_test"):
            modules[name] = ModuleType(name)
            modules[name].__path__ = []

        class Coordinator:
            def __init__(self, hass, logger, **kwargs):
                self.hass = hass
                self.data = None
                self.last_update_success = True
                self.update_interval = kwargs["update_interval"]

            async def async_refresh(self):
                try:
                    self.data = await self._async_update_data()
                    self.last_update_success = True
                except UpdateFailed:
                    self.last_update_success = False

        class CoordinatorEntity:
            def __init__(self, coordinator):
                self.coordinator = coordinator

            @property
            def available(self):
                return self.coordinator.last_update_success

        class SwitchEntity:
            pass

        class UpdateFailed(Exception):
            pass

        class HomeAssistantError(Exception):
            pass

        self.error = HomeAssistantError
        modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = Coordinator
        modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = CoordinatorEntity
        modules["homeassistant.helpers.update_coordinator"].UpdateFailed = UpdateFailed
        modules["homeassistant.components.switch"].SwitchEntity = SwitchEntity
        modules["homeassistant.exceptions"].HomeAssistantError = HomeAssistantError
        modules["homeassistant.helpers.device_registry"].DeviceInfo = lambda **kwargs: kwargs
        context = patch.dict(sys.modules, modules)
        context.start()
        self.addCleanup(context.stop)
        for name in ("const", "convector_antifreeze"):
            spec = importlib.util.spec_from_file_location(f"antifreeze_test.{name}", ROOT / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
        self.module = module
        self.heater = SimpleNamespace(
            name="Test", device_id="test", id="test",
            async_get_antifreeze_enabled=AsyncMock(return_value=False),
            async_set_antifreeze_enabled=AsyncMock(),
        )
        self.climate = SimpleNamespace(data={"HTRCNV": {"test": self.heater}})
        self.coordinator = module.IoTConvectorAntifreezeCoordinator(None, self.climate, "test")
        self.switch = module.IoTConvectorAntifreezeSwitch(self.coordinator, self.heater)

    async def test_unknown_initial_state_is_unavailable_then_off_is_available(self):
        self.assertFalse(self.switch.available)
        self.assertIsNone(self.switch.is_on)
        await self.coordinator.async_refresh()
        self.assertTrue(self.switch.available)
        self.assertIs(self.switch.is_on, False)

    async def test_on_and_off_read_back_the_device(self):
        self.heater.async_get_antifreeze_enabled.return_value = True
        await self.switch.async_turn_on()
        self.heater.async_set_antifreeze_enabled.assert_awaited_once_with(True)
        self.assertIs(self.switch.is_on, True)
        self.heater.async_get_antifreeze_enabled.return_value = False
        await self.switch.async_turn_off()
        self.heater.async_set_antifreeze_enabled.assert_awaited_with(False)
        self.assertIs(self.switch.is_on, False)

    async def test_readback_does_not_assume_write_applied(self):
        # A success acknowledgement alone must not make the switch optimistic.
        await self.switch.async_turn_on()
        self.assertIs(self.switch.is_on, False)

    async def test_external_app_change_is_seen_on_refresh(self):
        await self.coordinator.async_refresh()
        self.heater.async_get_antifreeze_enabled.return_value = True
        await self.coordinator.async_refresh()
        self.assertIs(self.switch.is_on, True)
        self.assertEqual(self.coordinator.update_interval.total_seconds(), 30)

    async def test_rejected_write_does_not_change_state(self):
        await self.coordinator.async_refresh()
        self.heater.async_set_antifreeze_enabled.side_effect = ValueError("test rejection")
        with self.assertRaises(self.error):
            await self.switch.async_turn_on()
        self.assertIs(self.switch.is_on, False)

    async def test_read_failure_only_marks_switch_unavailable(self):
        self.heater.async_get_antifreeze_enabled.side_effect = ValueError("test failure")
        await self.coordinator.async_refresh()
        self.assertFalse(self.switch.available)
        self.assertIn("test", self.climate.data["HTRCNV"])

    async def test_uses_refreshed_wrapper_instead_of_stale_instance(self):
        newer = SimpleNamespace(async_get_antifreeze_enabled=AsyncMock(return_value=True))
        self.climate.data["HTRCNV"]["test"] = newer
        await self.coordinator.async_refresh()
        newer.async_get_antifreeze_enabled.assert_awaited_once()
        self.assertTrue(self.switch.is_on)

    async def test_climate_and_switch_share_one_polling_coordinator(self):
        tasks = []
        def create_task(coroutine):
            task = asyncio.create_task(coroutine)
            tasks.append(task)
            return task
        callbacks = []
        hass = SimpleNamespace(async_create_task=create_task)
        entry = SimpleNamespace(async_on_unload=callbacks.append)
        data = SimpleNamespace(coordinator=self.climate, antifreeze_coordinators={})
        first = self.module.get_antifreeze_coordinator(hass, entry, data, self.heater)
        second = self.module.get_antifreeze_coordinator(hass, entry, data, self.heater)
        self.assertIs(first, second)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(len(callbacks), 1)
        await asyncio.gather(*tasks)
        self.heater.async_get_antifreeze_enabled.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
