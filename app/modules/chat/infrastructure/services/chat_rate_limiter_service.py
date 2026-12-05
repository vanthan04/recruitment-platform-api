"""ChatGateway's send/read rate limits, keyed by user id (a socket id resets on
every reconnect, which would let a client dodge the limit by reconnecting).

Redis-backed when REDIS_URL is set, so the limit is shared across instances;
otherwise an in-memory sliding window (correct for a single instance only).
"""

from __future__ import annotations

import secrets
import time

from redis.asyncio import Redis

from app.common.redis.redis_client import REDIS_CLIENT

SEND_RATE_LIMIT = 20
SEND_RATE_WINDOW_MS = 10_000
READ_RATE_LIMIT = 30
READ_RATE_WINDOW_MS = 10_000

# Evicts entries older than the window, then admits this call only if still
# under the limit — server-side in Lua so check-then-add can't race. Only
# admitted calls are recorded, so a burst of rejected calls doesn't grow the set.
SLIDING_WINDOW_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)
if count < limit then
  redis.call('ZADD', key, now, member)
  redis.call('PEXPIRE', key, window)
  return 1
end
return 0
"""


def _now_ms() -> int:
    return int(time.time() * 1000)


class ChatRateLimiterService:
    def __init__(self, redis: Redis | None) -> None:
        self._redis = redis
        # In-memory fallback state only — never touched when Redis is configured.
        self._send_timestamps: dict[str, list[int]] = {}
        self._read_timestamps: dict[str, list[int]] = {}

    async def consume_send_quota(self, user_id: str) -> bool:
        return await self._consume(
            "chat:ratelimit:send",
            user_id,
            SEND_RATE_LIMIT,
            SEND_RATE_WINDOW_MS,
            self._send_timestamps,
        )

    async def consume_read_quota(self, user_id: str) -> bool:
        return await self._consume(
            "chat:ratelimit:read",
            user_id,
            READ_RATE_LIMIT,
            READ_RATE_WINDOW_MS,
            self._read_timestamps,
        )

    def clear_in_memory_quota(self, user_id: str) -> None:
        """Called once a user's last socket closes; only meaningful for the
        in-memory fallback (a Redis key expires on its own)."""
        self._send_timestamps.pop(user_id, None)
        self._read_timestamps.pop(user_id, None)

    async def _consume(
        self,
        key_prefix: str,
        user_id: str,
        limit: int,
        window_ms: int,
        fallback: dict[str, list[int]],
    ) -> bool:
        if self._redis is not None:
            return await self._consume_redis(f"{key_prefix}:{user_id}", limit, window_ms)
        return self._consume_in_memory(fallback, user_id, limit, window_ms)

    async def _consume_redis(self, key: str, limit: int, window_ms: int) -> bool:
        now = _now_ms()
        # Unique per call so two calls in the same millisecond don't collide.
        member = f"{now}-{secrets.token_hex(6)}"
        allowed = await self._redis.eval(  # type: ignore[union-attr,misc]
            SLIDING_WINDOW_SCRIPT, 1, key, now, window_ms, limit, member
        )
        return int(allowed) == 1

    @staticmethod
    def _consume_in_memory(
        store: dict[str, list[int]], key: str, limit: int, window_ms: int
    ) -> bool:
        """Sliding window: false (without consuming) once over budget."""
        now = _now_ms()
        timestamps = [t for t in store.get(key, []) if now - t < window_ms]
        timestamps.append(now)
        store[key] = timestamps
        return len(timestamps) <= limit


def chat_rate_limiter_factory(container) -> ChatRateLimiterService:  # type: ignore[no-untyped-def]
    return ChatRateLimiterService(container.resolve(REDIS_CLIENT))
