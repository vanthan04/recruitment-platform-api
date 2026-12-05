from __future__ import annotations

from redis.asyncio import Redis

from app.common.config.settings import Settings
from app.modules.auth.application.ports.login_attempt_tracker_port import (
    ILoginAttemptTrackerPort,
)

FAIL_KEY_PREFIX = "auth:login-fail:"
LOCK_KEY_PREFIX = "auth:login-lock:"


class LoginAttemptRedisAdapter(ILoginAttemptTrackerPort):
    """Same Redis keys as the NestJS adapter, so a lockout set by either backend
    applies to both while they run side by side.

    No Redis configured (``REDIS_URL`` unset): every call is a no-op and
    ``is_locked`` is always ``False``, so login works rather than failing to boot
    or silently blocking everyone."""

    def __init__(self, redis: Redis | None, settings: Settings) -> None:
        self._redis = redis
        self._max_attempts = settings.login_lockout_max_attempts
        self._window_seconds = settings.login_lockout_window_seconds
        self._lockout_seconds = settings.login_lockout_duration_seconds

    async def is_locked(self, identifier: str) -> bool:
        if self._redis is None:
            return False
        return await self._redis.exists(self._lock_key(identifier)) == 1

    async def register_failure(self, identifier: str) -> None:
        if self._redis is None:
            return
        key = self._fail_key(identifier)
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, self._window_seconds)
        if count >= self._max_attempts:
            await self._redis.set(self._lock_key(identifier), "1", ex=self._lockout_seconds)

    async def reset_on_success(self, identifier: str) -> None:
        if self._redis is None:
            return
        await self._redis.delete(self._fail_key(identifier), self._lock_key(identifier))

    @staticmethod
    def _fail_key(identifier: str) -> str:
        return f"{FAIL_KEY_PREFIX}{identifier}"

    @staticmethod
    def _lock_key(identifier: str) -> str:
        return f"{LOCK_KEY_PREFIX}{identifier}"
