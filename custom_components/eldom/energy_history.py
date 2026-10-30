"""Convert device hour slots to deterministic external energy statistics.

This module has no HA imports so date mapping and re-import behavior can be
tested independently. UTC-midnight device timestamps are calendar labels;
hour slots are interpreted in the explicitly selected HA timezone.
"""

from datetime import datetime, time, timedelta, timezone
import math

UTC = timezone.utc
HOUR = timedelta(hours=1)


def completed_hours(records, zone, now):
    """Map completed, unambiguous device hours to UTC; never fill missing days."""
    hours = {}
    skipped_dates = set()
    now_utc = now.astimezone(UTC)
    for record in records:
        start = datetime.combine(record.date, time(), zone)
        end = datetime.combine(record.date + timedelta(days=1), time(), zone)
        if end.astimezone(UTC) - start.astimezone(UTC) != timedelta(days=1):
            skipped_dates.add(record.date.isoformat())
            continue
        if len(record.hourly_energy) != 24:
            raise ValueError("Expected 24 hourly energy counters")
        for index, energy in enumerate(record.hourly_energy):
            if not math.isfinite(energy) or energy < 0:
                raise ValueError("Invalid hourly energy value")
            utc_start = (start + index * HOUR).astimezone(UTC)
            if utc_start.minute or utc_start.second:
                raise ValueError("Hourly import requires whole-hour timezone offsets")
            if utc_start + HOUR <= now_utc:
                hours[utc_start.isoformat()] = energy
    return hours, sorted(skipped_dates)


def merge_history(previous, incoming, old_anchors, *, replay=False):
    """Upsert by UTC start and recompute sums after the earliest changed hour.

    Anchors provide a zero baseline before the first interval, so the first
    interval counts too. If an older day arrives later, keep the previous
    anchor and update its cumulative sum, preventing a stale zero in the DB.
    """
    hours = dict(previous)
    changed = [key for key, value in incoming.items() if hours.get(key) != value]
    hours.update(incoming)
    anchors = set(old_anchors)
    if not hours:
        return hours, sorted(anchors), []
    baseline = (datetime.fromisoformat(min(hours)) - HOUR).isoformat()
    if baseline not in anchors:
        anchors.add(baseline)
        changed.append(baseline)
    if not changed and not replay:
        return hours, sorted(anchors), []
    cutoff = None if replay else min(changed)
    rows = []
    running = 0.0
    for key in sorted(set(hours) | anchors):
        running = math.fsum((running, hours.get(key, 0.0)))
        if cutoff is None or key >= cutoff:
            rows.append({
                "start": datetime.fromisoformat(key),
                "state": round(running, 8),
                "sum": round(running, 8),
            })
    return hours, sorted(anchors), rows
