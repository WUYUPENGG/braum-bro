"""Bounded latency samples. Durations are in milliseconds, never wall-clock times."""

from collections import defaultdict, deque
from math import ceil
from threading import Lock


class ShopMetrics:
    def __init__(self):
        self._lock = Lock()
        self._samples = defaultdict(lambda: deque(maxlen=256))

    def record(self, **durations: float) -> None:
        with self._lock:
            for stage, ms in durations.items():
                self._samples[stage].append(ms)

    def summary(self) -> dict:
        with self._lock:
            samples = {key: list(values) for key, values in self._samples.items()}
        result = {}
        for stage, values in samples.items():
            values.sort()
            n = len(values)
            result[stage] = {
                "count": n,
                "p50": round(values[ceil(n * 0.50) - 1], 3),
                "p95": round(values[ceil(n * 0.95) - 1], 3),
            }
        return result
