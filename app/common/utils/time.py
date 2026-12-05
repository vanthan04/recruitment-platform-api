from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Naive UTC "now".

    The schema is Prisma's: ``TIMESTAMP(3)`` *without* time zone, always
    written in UTC. Keeping datetimes naive-UTC everywhere means values read
    from and written to the database compare correctly with "now".
    """
    return datetime.now(UTC).replace(tzinfo=None)


def to_naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def to_iso_z(value: datetime) -> str:
    """JavaScript ``Date#toISOString()`` format (``2026-01-31T09:05:00.123Z``), as NestJS sent."""
    value = to_naive_utc(value)
    return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}Z"
