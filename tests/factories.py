"""Shared test builders. Settings here are dummies: nothing in the unit/API
tests talks to a real database, Redis or SMTP server."""

from __future__ import annotations

from typing import Any

from app.common.config.settings import Settings


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "node_env": "test",
        "database_url": "postgresql+asyncpg://test:test@127.0.0.1:1/unused",
        "jwt_secret": "test-access-secret-" + "x" * 16,
        "jwt_expiration": "15m",
        "jwt_refresh_secret": "test-refresh-secret-" + "y" * 16,
        "jwt_refresh_expiration": "7d",
        # Empty: no Redis, so throttling and login lockout fall back to memory / no-op.
        "redis_url": "",
        "mail_host": "localhost",
        "mail_port": 1025,
        "mail_user": "test",
        "mail_pass": "test",
        "mail_from": "no-reply@example.test",
        "storage_provider": "s3",
        "s3_region": "test",
        "s3_bucket": "test",
        "s3_access_key": "test",
        "s3_secret_key": "test",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]
