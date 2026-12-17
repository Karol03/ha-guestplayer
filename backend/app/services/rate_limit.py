"""Per-device limits for what an authorized guest may do, so one token cannot flood Music Assistant."""

from __future__ import annotations

import time
from collections import deque


class RateLimited(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__("too many requests")
        self.retry_after = retry_after


class SlidingWindowLimiter:
    """At most `limit` events per `window_seconds` for each key; memory is bounded."""

    def __init__(self, limit: int, window_seconds: float, max_keys: int = 10000) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str) -> None:
        """Record one event for key, or raise RateLimited when the key is over its limit."""
        now = time.monotonic()
        events = self._events.get(key)
        if events is None:
            if len(self._events) >= self.max_keys:
                self._evict(now)
            events = self._events[key] = deque()
        while events and now - events[0] >= self.window_seconds:
            events.popleft()
        if len(events) >= self.limit:
            raise RateLimited(max(1, int(self.window_seconds - (now - events[0])) + 1))
        events.append(now)

    def _evict(self, now: float) -> None:
        for key in list(self._events):
            events = self._events[key]
            if not events or now - events[-1] >= self.window_seconds:
                del self._events[key]
        while len(self._events) >= self.max_keys:
            del self._events[next(iter(self._events))]

    def reset(self) -> None:
        self._events.clear()
