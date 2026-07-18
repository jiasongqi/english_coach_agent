"""In-memory sliding-window rate limiter for REST and WebSocket."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from threading import Lock
from typing import Dict, List

from config import settings


@dataclass
class _Bucket:
    timestamps: List[float] = field(default_factory=list)


class RateLimiter:
    """Thread-safe sliding window rate limiter keyed by arbitrary string."""

    def __init__(self, max_requests: int, window_sec: int):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._buckets: Dict[str, _Bucket] = defaultdict(_Bucket)
        self._lock = Lock()

    def is_allowed(self, key: str) -> bool:
        """Return True if the request is within limits."""
        if not settings.rate_limit_enabled:
            return True
        now = time.monotonic()
        cutoff = now - self.window_sec
        with self._lock:
            bucket = self._buckets[key]
            bucket.timestamps = [t for t in bucket.timestamps if t > cutoff]
            if len(bucket.timestamps) >= self.max_requests:
                return False
            bucket.timestamps.append(now)
            return True

    def remaining(self, key: str) -> int:
        """Return remaining requests in the current window."""
        now = time.monotonic()
        cutoff = now - self.window_sec
        with self._lock:
            bucket = self._buckets[key]
            active = [t for t in bucket.timestamps if t > cutoff]
            return max(0, self.max_requests - len(active))


# Global limiters
rest_limiter = RateLimiter(
    max_requests=settings.rate_limit_requests,
    window_sec=settings.rate_limit_window_sec,
)
ws_limiter = RateLimiter(
    max_requests=settings.ws_rate_limit_messages,
    window_sec=settings.rate_limit_window_sec,
)
llm_limiter = RateLimiter(
    max_requests=max(10, settings.rate_limit_requests // 2),
    window_sec=settings.rate_limit_window_sec,
)
