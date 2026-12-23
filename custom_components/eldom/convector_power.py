"""Estimate interval consumption from consecutive regular status replies."""


class ConvectorPowerTracker:
    """Never bridge outages, resets or stale samples; Wh is an assumption."""

    def __init__(self):
        self.previous = None

    def update(self, heater):
        if not heater.available:
            self.previous = None
            return
        counters = (heater.day_energy_consumption, heater.night_energy_consumption)
        if None in counters:
            self.previous = None
            return
        sample = (heater.counter_sample_time, heater.counter_timestamp, counters)
        previous, self.previous = self.previous, sample
        if previous is None:
            return
        elapsed = sample[0] - previous[0]
        if not 5 <= elapsed <= 120:
            return
        if sample[1] is not None and previous[1] is not None:
            device_elapsed = sample[1] - previous[1]
            # Detect duplicate cached status and device clock jumps.
            if device_elapsed <= 0 or abs(device_elapsed - elapsed) > 15:
                return
        deltas = [current - old for current, old in zip(counters, previous[2])]
        if any(delta < 0 for delta in deltas):
            return
        delta = sum(deltas)
        heater.recent_consumption = delta > 0
        heater.estimated_average_power = round(delta * 3600 / elapsed, 1)
        heater.counter_interval_seconds = round(elapsed, 1)
