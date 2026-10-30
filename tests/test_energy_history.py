"""Pure regression tests for device hour mapping and cumulative history."""

from datetime import date, datetime, timezone
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from zoneinfo import ZoneInfo

PATH = Path(__file__).parents[1] / "custom_components/eldom/energy_history.py"
SPEC = importlib.util.spec_from_file_location("eldom_energy_history_test", PATH)
history = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(history)
UTC = timezone.utc
SOFIA = ZoneInfo("Europe/Sofia")


def record(day, value=0.1):
    return SimpleNamespace(date=day, hourly_energy=(value,) * 24)


class HourMappingTests(unittest.TestCase):
    def test_sofia_winter_completed_hours_only(self):
        hours, skipped = history.completed_hours(
            [record(date(2026, 10, 30))], SOFIA,
            datetime(2026, 10, 30, 10, 25, tzinfo=UTC),
        )
        self.assertEqual(len(hours), 12)  # 12:25 local; 00 through 11 complete.
        self.assertEqual(min(hours), "2026-10-29T22:00:00+00:00")
        self.assertEqual(max(hours), "2026-10-30T09:00:00+00:00")
        self.assertFalse(skipped)

    def test_summer_offset(self):
        hours, _ = history.completed_hours(
            [record(date(2026, 7, 1))], SOFIA,
            datetime(2026, 7, 2, tzinfo=UTC),
        )
        self.assertEqual(len(hours), 24)
        self.assertEqual(min(hours), "2026-06-30T21:00:00+00:00")

    def test_both_dst_transition_days_are_skipped(self):
        hours, skipped = history.completed_hours(
            [record(date(2026, 3, 29)), record(date(2026, 10, 25))],
            SOFIA, datetime(2026, 11, 1, tzinfo=UTC),
        )
        self.assertFalse(hours)
        self.assertEqual(skipped, ["2026-03-29", "2026-10-25"])

    def test_future_days_are_not_imported(self):
        hours, _ = history.completed_hours(
            [record(date(2026, 11, 1))], SOFIA,
            datetime(2026, 10, 30, tzinfo=UTC),
        )
        self.assertFalse(hours)

    def test_missing_dates_are_not_filled(self):
        hours, _ = history.completed_hours(
            [record(date(2026, 10, 28)), record(date(2026, 10, 30))],
            SOFIA, datetime(2026, 11, 1, tzinfo=UTC),
        )
        self.assertEqual(len(hours), 48)

    def test_invalid_counter_is_rejected(self):
        with self.assertRaises(ValueError):
            history.completed_hours([record(date(2026, 10, 28), float("nan"))],
                                    SOFIA, datetime(2026, 11, 1, tzinfo=UTC))


class MergeTests(unittest.TestCase):
    A = "2026-10-30T08:00:00+00:00"
    B = "2026-10-30T09:00:00+00:00"

    def test_baseline_counts_first_hour(self):
        _, _, rows = history.merge_history({}, {self.A: 1.2}, [])
        self.assertEqual([row["sum"] for row in rows], [0, 1.2])

    def test_duplicate_poll_does_not_add_energy(self):
        hours, anchors, rows = history.merge_history({}, {self.A: 1.2}, [])
        _, _, repeated = history.merge_history(hours, {self.A: 1.2}, anchors)
        self.assertEqual(repeated, [])

    def test_correction_recalculates_later_sums(self):
        hours, anchors, _ = history.merge_history({}, {self.A: 1, self.B: 2}, [])
        _, _, rows = history.merge_history(hours, {self.A: 0.5}, anchors)
        self.assertEqual([row["sum"] for row in rows], [0.5, 2.5])

    def test_late_older_day_updates_old_baseline(self):
        hours, anchors, _ = history.merge_history({}, {self.A: 1}, [])
        old_anchor = anchors[0]
        older = "2026-10-28T08:00:00+00:00"
        _, _, rows = history.merge_history(hours, {older: 2}, anchors)
        sums = {row["start"].isoformat(): row["sum"] for row in rows}
        self.assertEqual(sums[old_anchor], 2)
        self.assertEqual(sums[self.A], 3)

    def test_restart_replay_is_identical(self):
        hours, anchors, rows = history.merge_history({}, {self.A: 1, self.B: 2}, [])
        _, _, replay = history.merge_history(hours, {}, anchors, replay=True)
        self.assertEqual(rows, replay)

    def test_zero_hour_is_retained(self):
        hours, _, rows = history.merge_history({}, {self.A: 0}, [])
        self.assertIn(self.A, hours)
        self.assertEqual(rows[-1]["sum"], 0)

    def test_interval_precision_does_not_accumulate_rounding_error(self):
        incoming = {(datetime(2026, 10, 30, hour, tzinfo=UTC)).isoformat(): 0.06666
                    for hour in range(24)}
        _, _, rows = history.merge_history({}, incoming, [])
        self.assertAlmostEqual(rows[-1]["sum"], 1.59984)


if __name__ == "__main__":
    unittest.main()
