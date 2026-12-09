"""Native climate-feature regression tests with HA interfaces stubbed."""

from enum import IntFlag
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class PresetTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        names = ["homeassistant", "homeassistant.components", "homeassistant.components.climate",
                 "homeassistant.config_entries", "homeassistant.const", "homeassistant.core",
                 "homeassistant.exceptions", "homeassistant.helpers",
                 "homeassistant.helpers.device_registry", "homeassistant.helpers.entity_platform",
                 "homeassistant.helpers.update_coordinator", "preset_test",
                 "preset_test.coordinator", "preset_test.eldom_convector", "preset_test.models",
                 "preset_test.convector_antifreeze"]
        modules = {name: ModuleType(name) for name in names}
        for module in modules.values():
            module.__path__ = []

        class Flags(IntFlag):
            TARGET_TEMPERATURE = 1
            TURN_ON = 2
            TURN_OFF = 4
            PRESET_MODE = 8

        class ClimateEntity:
            pass

        class CoordinatorEntity:
            def __init__(self, coordinator):
                self.coordinator = coordinator
                self.writes = 0
                self.removers = []

            async def async_added_to_hass(self):
                pass

            def async_write_ha_state(self):
                self.writes += 1

            def async_on_remove(self, callback):
                self.removers.append(callback)

        class HomeAssistantError(Exception):
            pass

        modules["homeassistant.components.climate"].ClimateEntity = ClimateEntity
        modules["homeassistant.components.climate"].ClimateEntityFeature = Flags
        modules["homeassistant.components.climate"].HVACMode = str
        modules["homeassistant.config_entries"].ConfigEntry = object
        modules["homeassistant.const"].UnitOfTemperature = SimpleNamespace(CELSIUS="°C")
        modules["homeassistant.core"].HomeAssistant = object
        modules["homeassistant.core"].callback = lambda method: method
        modules["homeassistant.exceptions"].HomeAssistantError = HomeAssistantError
        modules["homeassistant.helpers.device_registry"].DeviceInfo = lambda **kwargs: kwargs
        modules["homeassistant.helpers.entity_platform"].AddEntitiesCallback = object
        modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = CoordinatorEntity
        modules["preset_test.coordinator"].EldomCoordinator = object
        modules["preset_test.eldom_convector"].EldomConvectorHeater = object
        modules["preset_test.eldom_convector"].IoTEldomConvectorHeater = object
        modules["preset_test.models"].EldomData = object
        modules["preset_test.convector_antifreeze"].get_antifreeze_coordinator = lambda *args: None
        context = patch.dict(sys.modules, modules)
        context.start()
        self.addCleanup(context.stop)
        for name in ("const", "climate"):
            spec = importlib.util.spec_from_file_location(f"preset_test.{name}", ROOT / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
        self.module = module
        self.flags = Flags
        self.error = HomeAssistantError
        self.listeners = []
        def listen(callback):
            self.listeners.append(callback)
            return lambda: self.listeners.remove(callback)
        self.af = SimpleNamespace(data=False, last_update_success=True,
                                  async_set_enabled=AsyncMock(), async_add_listener=listen)
        self.heater = SimpleNamespace(
            device_id="test", current_operation="off", target_temperature=12,
            set_operation_mode=AsyncMock(), set_temperature=AsyncMock(),
        )
        self.climate = self.module.IoTEldomConvectorHeaterEntity(
            self.heater, SimpleNamespace(), self.af
        )

    async def test_feature_is_available_only_on_legacy_iot_entity(self):
        self.assertTrue(self.climate.supported_features & self.flags.PRESET_MODE)
        other = self.module.EldomConvectorHeaterEntity(self.heater, SimpleNamespace())
        self.assertFalse(other.supported_features & self.flags.PRESET_MODE)

    async def test_all_four_hvac_and_protection_combinations_are_independent(self):
        for hvac in ("off", "heat"):
            self.heater.current_operation = hvac
            for enabled in (False, True):
                self.af.data = enabled
                choice = "Antifreeze on" if enabled else "Antifreeze off"
                self.assertEqual(self.climate.preset_mode, choice)
                await self.climate.async_set_preset_mode(choice)
                self.af.async_set_enabled.assert_awaited_with(enabled)
                self.assertEqual(self.climate.hvac_mode, hvac)
                self.assertEqual(self.climate.target_temperature, 12)
        self.heater.set_operation_mode.assert_not_awaited()
        self.heater.set_temperature.assert_not_awaited()

    async def test_unknown_readback_is_not_presented_as_protection_off(self):
        self.af.data = None
        self.assertIsNone(self.climate.preset_mode)
        self.af.data = False
        self.af.last_update_success = False
        self.assertIsNone(self.climate.preset_mode)

    async def test_invalid_preset_cannot_send_a_command(self):
        with self.assertRaises(self.error):
            await self.climate.async_set_preset_mode("eco")
        self.af.async_set_enabled.assert_not_awaited()

    async def test_switch_or_app_refresh_updates_preset_and_listener_is_removed(self):
        await self.climate.async_added_to_hass()
        self.assertEqual(len(self.listeners), 1)
        self.af.data = True
        self.listeners[0]()
        self.assertEqual(self.climate.preset_mode, "Antifreeze on")
        self.assertEqual(self.climate.writes, 1)
        self.climate.removers[0]()
        self.assertFalse(self.listeners)

    async def test_device_failure_is_propagated_without_optimistic_change(self):
        self.af.async_set_enabled.side_effect = self.error("test rejection")
        with self.assertRaises(self.error):
            await self.climate.async_set_preset_mode("Antifreeze on")
        self.assertEqual(self.climate.preset_mode, "Antifreeze off")
        self.assertEqual(self.climate.writes, 0)
