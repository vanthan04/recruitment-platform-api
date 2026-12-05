from __future__ import annotations

import time


class SlidingWindowLimiter:
    """In-memory sliding-window rate limiter, keyed by an arbitrary string (a
    socket id). Per-process on purpose: signaling for one room only ever flows
    through the one backend instance both sockets are connected to, and the
    backend runs as a single long-lived process."""

    def __init__(self, max_hits: int, window_ms: int) -> None:
        self._max = max_hits
        self._window_ms = window_ms
        self._hits: dict[str, list[float]] = {}

    def try_consume(self, key: str, now_ms: float | None = None) -> bool:
        """Records one hit and returns whether it is within the limit."""
        now = time.time() * 1000 if now_ms is None else now_ms
        cutoff = now - self._window_ms
        recent = [t for t in self._hits.get(key, []) if t > cutoff]
        if len(recent) >= self._max:
            self._hits[key] = recent
            return False
        recent.append(now)
        self._hits[key] = recent
        return True

    def clear(self, key: str) -> None:
        self._hits.pop(key, None)
