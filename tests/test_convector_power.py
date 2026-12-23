"""Status polling estimates and offline recovery without a live heater."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/eldom"
spec = importlib.util.spec_from_file_location("power", ROOT / "convector_power.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def heater(t, day=1000, night=2000, *, available=True, dt=None):
    return SimpleNamespace(available=available, day_energy_consumption=day,
                           night_energy_consumption=night, counter_sample_time=t,
                           counter_timestamp=dt, recent_consumption=None,
                           estimated_average_power=None, counter_interval_seconds=None)


class PowerTests(unittest.TestCase):
    def setUp(self):
        self.tracker = module.ConvectorPowerTracker()

    def test_consumption_and_idle_samples_across_tariff_change(self):
        first = heater(0, dt=100)
        self.tracker.update(first)
        self.assertIsNone(first.estimated_average_power)
        next_sample = heater(30, 1010, 2007, dt=130)
        self.tracker.update(next_sample)
        self.assertTrue(next_sample.recent_consumption)
        self.assertEqual(next_sample.estimated_average_power, 2040)
        self.assertEqual(next_sample.counter_interval_seconds, 30)
        idle = heater(60, 1010, 2007, dt=160)
        self.tracker.update(idle)
        self.assertFalse(idle.recent_consumption)
        self.assertEqual(idle.estimated_average_power, 0)

    def test_missing_offline_reset_and_long_gap_need_new_baseline(self):
        for invalid in (heater(30, available=False), heater(30, day=None),
                        heater(30, day=0), heater(500), heater(30, dt=100)):
            with self.subTest(invalid=invalid):
                tracker = module.ConvectorPowerTracker()
                tracker.update(heater(0, dt=100))
                tracker.update(invalid)
                self.assertIsNone(invalid.recent_consumption)
                # Outage must not be interpreted as no usage or power spike.
                if not invalid.available or invalid.day_energy_consumption is None:
                    recovered = heater(60, 1100, 2000, dt=160)
                    tracker.update(recovered)
                    self.assertIsNone(recovered.estimated_average_power)
                if invalid.day_energy_consumption == 0:
                    recovered = heater(60, 10, 2000, dt=160)
                    tracker.update(recovered)
                    self.assertEqual(recovered.estimated_average_power, 1200)

    def test_fractional_interval_and_missing_device_time(self):
        self.tracker.update(heater(1.0))
        sample = heater(41.0, 1020, 2000)
        self.tracker.update(sample)
        self.assertEqual(sample.estimated_average_power, 1800)
