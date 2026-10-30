"""Importer lifecycle checks with HA storage/recorder APIs stubbed.

These exercise the real importer, but do not replace a live HA Recorder test.
"""

from datetime import date, datetime, timezone
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class ImporterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        modules = {}
        for name in ("homeassistant", "homeassistant.components",
                     "homeassistant.components.recorder",
                     "homeassistant.components.recorder.models",
                     "homeassistant.components.recorder.statistics",
                     "homeassistant.const", "homeassistant.helpers",
                     "homeassistant.helpers.storage", "homeassistant.util",
                     "homeassistant.util.unit_conversion", "test_eldom"):
            modules[name] = ModuleType(name)
            modules[name].__path__ = []
        self.storage = SimpleNamespace(async_load=AsyncMock(return_value=None),
                                       async_save=AsyncMock())
        modules["homeassistant.helpers.storage"].Store = MagicMock(return_value=self.storage)
        self.add = MagicMock()
        modules["homeassistant.components.recorder.statistics"].async_add_external_statistics = self.add
        modules["homeassistant.components.recorder.models"].StatisticMeanType = SimpleNamespace(NONE=0)
        modules["homeassistant.const"].UnitOfEnergy = SimpleNamespace(KILO_WATT_HOUR="kWh")
        modules["homeassistant.util"].slugify = lambda value: value.lower()
        modules["homeassistant.util"].dt = SimpleNamespace(
            get_time_zone=ZoneInfo,
            utcnow=lambda: datetime(2026, 10, 30, 10, 25, tzinfo=timezone.utc),
        )
        modules["homeassistant.util.unit_conversion"].EnergyConverter = SimpleNamespace(UNIT_CLASS="energy")
        self.modules = patch.dict(sys.modules, modules)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        for name in ("const", "energy_history", "convector_statistics"):
            spec = importlib.util.spec_from_file_location(f"test_eldom.{name}", ROOT / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
        self.cls = sys.modules["test_eldom.convector_statistics"].IoTConvectorStatisticsImporter
        self.hass = SimpleNamespace(config=SimpleNamespace(
            components={"recorder"}, time_zone="Europe/Sofia"))
        self.records = [SimpleNamespace(date=date(2026, 10, 30), hourly_energy=(0.1,) * 24)]

    async def test_metadata_completed_hours_and_duplicate_poll(self):
        importer = self.cls(self.hass, "ABC123")
        await importer.async_import(self.records, "Test heater")
        _, metadata, rows = self.add.call_args.args
        self.assertEqual(metadata["statistic_id"], "eldom:abc123_imported_energy")
        self.assertEqual(metadata["unit_class"], "energy")
        self.assertEqual(metadata["mean_type"], 0)
        self.assertEqual(len(rows), 13)  # baseline + 12 completed hours
        self.assertAlmostEqual(rows[-1]["sum"], 1.2)
        await importer.async_import(self.records, "Test heater")
        self.assertEqual(self.add.call_count, 1)

    async def test_restart_loads_and_replays_saved_history(self):
        await self.cls(self.hass, "ABC123").async_import(self.records, "Test")
        saved = self.storage.async_save.call_args.args[0]
        original_rows = self.add.call_args.args[2]
        self.storage.async_load.return_value = saved
        await self.cls(self.hass, "ABC123").async_import([], "Test")
        self.assertEqual(original_rows, self.add.call_args.args[2])

    async def test_timezone_change_requires_review(self):
        importer = self.cls(self.hass, "ABC123")
        await importer.async_import(self.records, "Test")
        self.hass.config.time_zone = "UTC"
        with self.assertRaises(ValueError):
            await importer.async_import(self.records, "Test")
        self.assertEqual(self.add.call_count, 1)

    async def test_failed_queue_submission_can_be_retried(self):
        importer = self.cls(self.hass, "ABC123")
        self.add.side_effect = RuntimeError("test queue failure")
        with self.assertRaises(RuntimeError):
            await importer.async_import(self.records, "Test")
        self.storage.async_save.assert_not_awaited()
        self.add.side_effect = None
        await importer.async_import(self.records, "Test")
        self.assertAlmostEqual(self.add.call_args.args[2][-1]["sum"], 1.2)

    async def test_without_recorder_no_import_is_attempted(self):
        self.hass.config.components = set()
        importer = self.cls(self.hass, "ABC123")
        await importer.async_import(self.records, "Test")
        self.add.assert_not_called()
        self.assertEqual(importer.last_error, "Recorder is not enabled")


if __name__ == "__main__":
    unittest.main()
