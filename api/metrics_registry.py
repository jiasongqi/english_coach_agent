"""Prometheus-style metrics for production observability."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Dict


@dataclass
class _Counter:
    value: int = 0


@dataclass
class _Gauge:
    value: float = 0.0


class MetricsRegistry:
    """Simple in-process metrics registry (Prometheus text format)."""

    def __init__(self) -> None:
        self._counters: Dict[str, _Counter] = {}
        self._gauges: Dict[str, _Gauge] = {}
        self._lock = Lock()

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            c = self._counters.setdefault(name, _Counter())
            c.value += amount

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            g = self._gauges.setdefault(name, _Gauge())
            g.value = value

    def render_prometheus(self) -> str:
        lines: list[str] = []
        with self._lock:
            for name, c in sorted(self._counters.items()):
                lines.append(f"# TYPE {name} counter")
                lines.append(f"{name} {c.value}")
            for name, g in sorted(self._gauges.items()):
                lines.append(f"# TYPE {name} gauge")
                lines.append(f"{name} {g.value}")
        lines.append(f"process_uptime_seconds {time.time() - _START_TIME:.0f}")
        return "\n".join(lines) + "\n"


_START_TIME = time.time()
metrics = MetricsRegistry()
