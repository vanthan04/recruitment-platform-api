"""Parses JWT lifetimes written for ``jsonwebtoken``/``ms`` (``"15m"``, ``"7d"``, ``"1h"``).

``JWT_EXPIRATION``/``JWT_REFRESH_EXPIRATION`` keep the exact same values they
had for the NestJS API. Like ``ms``, a bare number string means
*milliseconds* (so ``"3600"`` is 3.6 seconds, not an hour) — keep units on.
"""

from __future__ import annotations

import re

_UNITS_MS = {
    "ms": 1,
    "msec": 1,
    "msecs": 1,
    "millisecond": 1,
    "milliseconds": 1,
    "s": 1000,
    "sec": 1000,
    "secs": 1000,
    "second": 1000,
    "seconds": 1000,
    "m": 60_000,
    "min": 60_000,
    "mins": 60_000,
    "minute": 60_000,
    "minutes": 60_000,
    "h": 3_600_000,
    "hr": 3_600_000,
    "hrs": 3_600_000,
    "hour": 3_600_000,
    "hours": 3_600_000,
    "d": 86_400_000,
    "day": 86_400_000,
    "days": 86_400_000,
    "w": 604_800_000,
    "week": 604_800_000,
    "weeks": 604_800_000,
    "y": 31_557_600_000,
    "yr": 31_557_600_000,
    "yrs": 31_557_600_000,
    "year": 31_557_600_000,
    "years": 31_557_600_000,
}

_PATTERN = re.compile(r"^(-?(?:\d+)?\.?\d+)\s*([a-z]+)?$", re.IGNORECASE)


def parse_duration_seconds(value: str | int) -> int:
    """Lifetime in whole seconds (jsonwebtoken floors ``ms / 1000`` the same way)."""
    if isinstance(value, int):
        return value
    match = _PATTERN.match(value.strip())
    if not match:
        raise ValueError(f"Invalid duration: {value!r}")
    amount = float(match.group(1))
    unit = (match.group(2) or "ms").lower()
    if unit not in _UNITS_MS:
        raise ValueError(f"Invalid duration unit in {value!r}")
    return int(amount * _UNITS_MS[unit] // 1000)
