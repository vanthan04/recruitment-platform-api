from __future__ import annotations

import logging

from redis.asyncio import Redis

logger = logging.getLogger("RedisModule")


def create_redis_client(redis_url: str | None, *, is_production: bool) -> Redis | None:
    """Shared Redis client for distributed rate limiting and login lockout.

    ``None`` when REDIS_URL is unset (only possible outside the validated boot
    path, e.g. tests): dependents fall back to in-memory throttling and no
    account lockout. ``rediss://`` URLs (Upstash) get TLS from the scheme.
    """
    if not redis_url:
        message = (
            "REDIS_URL is not set — falling back to in-memory rate limiting and "
            "disabling account login-lockout tracking."
        )
        # In production this silently degrades a real security control.
        (logger.error if is_production else logger.warning)(message)
        return None
    return Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5,
        retry_on_timeout=True,
    )


REDIS_CLIENT = "REDIS_CLIENT"
"""Container key of the shared client (``Redis | None``), like Nest's ``@Inject(REDIS_CLIENT)``."""
