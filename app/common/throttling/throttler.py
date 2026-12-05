"""Per-IP, per-route rate limiting (port of @nestjs/throttler + its Redis storage).

As in the NestJS app: every route gets the global budget
(``GLOBAL_THROTTLE_LIMIT`` per 60 s) unless it declares its own (the auth
routes use ``AUTH_THROTTLE_LIMIT``), counted per route and per client IP,
shared across processes through Redis.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from abc import ABC, abstractmethod

from redis.asyncio import Redis

from app.common.exceptions.http_exception import TooManyRequestsException

logger = logging.getLogger("Throttler")

DEFAULT_TTL_SECONDS = 60


class ThrottlerStorage(ABC):
    @abstractmethod
    async def increment(self, key: str, ttl_seconds: int) -> tuple[int, int]:
        """Count one hit; returns (hits in the current window, seconds until it resets)."""


class RedisThrottlerStorage(ThrottlerStorage):
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def increment(self, key: str, ttl_seconds: int) -> tuple[int, int]:
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.ttl(key)
            hits, ttl = await pipe.execute()
        if ttl is None or ttl < 0:
            await self._redis.expire(key, ttl_seconds)
            ttl = ttl_seconds
        return int(hits), int(ttl)


class InMemoryThrottlerStorage(ThrottlerStorage):
    """Per-process fallback when Redis isn't configured."""

    def __init__(self) -> None:
        self._windows: dict[str, tuple[int, float]] = {}
        self._lock = asyncio.Lock()

    async def increment(self, key: str, ttl_seconds: int) -> tuple[int, int]:
        async with self._lock:
            now = time.monotonic()
            hits, expires_at = self._windows.get(key, (0, 0.0))
            if expires_at <= now:
                hits, expires_at = 0, now + ttl_seconds
            hits += 1
            self._windows[key] = (hits, expires_at)
            return hits, max(1, int(expires_at - now))


class Throttler:
    def __init__(self, storage: ThrottlerStorage, default_limit: int) -> None:
        self._storage = storage
        self.default_limit = default_limit

    async def hit(
        self,
        route_key: str,
        tracker: str,
        limit: int | None,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
    ) -> None:
        limit = limit or self.default_limit
        key = "throttle:" + hashlib.sha256(f"{route_key}-{tracker}".encode()).hexdigest()
        try:
            hits, ttl = await self._storage.increment(key, ttl_seconds)
        except Exception:
            # Fail open: a Redis outage must not take every route down with it.
            logger.exception("Rate-limit storage unavailable; request not counted")
            return
        if hits > limit:
            raise TooManyRequestsException(retry_after_seconds=ttl)
