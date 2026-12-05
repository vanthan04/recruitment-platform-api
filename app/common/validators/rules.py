"""class-validator style field checks for request DTOs.

class-validator runs every decorator on a property and reports *all* failed
constraints (it does not stop at the first), in the order the decorators were
registered — bottom-up in the source. ``check`` reproduces that so the
``VALIDATION_ERROR`` message lists the same strings in the same order:

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, v):
        return check(v, [(is_not_empty, "EMAIL_IS_REQUIRED"), (is_email, "EMAIL_IS_INVALID")])

Pair the field with ``Field(default=None, validate_default=True)`` so a missing
property goes through the same checks (``@IsNotEmpty`` message, not a generic one).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, time
from typing import Any
from urllib.parse import urlsplit

from email_validator import EmailNotValidError, validate_email

Rule = tuple[Callable[[Any], bool], str]


def check(value: Any, rules: Iterable[Rule]) -> Any:
    failures = [message for predicate, message in rules if not predicate(value)]
    if failures:
        raise ValueError(", ".join(failures))
    return value


def is_not_empty(value: Any) -> bool:
    return value is not None and value != ""


def is_string(value: Any) -> bool:
    return isinstance(value, str)


def min_length(n: int) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and len(value) >= n


def max_length(n: int) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and len(value) <= n


def is_in(allowed: Iterable[Any]) -> Callable[[Any], bool]:
    values = list(allowed)
    return lambda value: value in values


def is_email(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError:
        return False
    return True


def normalize_email(value: Any) -> Any:
    """``@Transform(({ value }) => value?.trim().toLowerCase())``."""
    return value.strip().lower() if isinstance(value, str) else value


_UUID = re.compile(r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$", re.I)


def optional(value: Any, rules: Iterable[Rule]) -> Any:
    """``@IsOptional()``: ``null``/missing skips every other check."""
    return value if value is None else check(value, rules)


def is_int(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and value.is_integer())


def min_value(n: int) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, int | float) and value >= n


def max_value(n: int) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, int | float) and value <= n


def is_array(value: Any) -> bool:
    return isinstance(value, list)


def each_string(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def is_boolean(value: Any) -> bool:
    """``@IsBoolean()``: a real JSON boolean only, never "true" or 1."""
    return isinstance(value, bool)


def is_uuid(value: Any) -> bool:
    return isinstance(value, str) and bool(_UUID.match(value))


def is_url(value: Any) -> bool:
    """``@IsUrl()`` with its defaults: http/https/ftp, protocol optional, a TLD required."""
    if not isinstance(value, str) or not value or any(c.isspace() for c in value):
        return False
    candidate = value if "://" in value else f"http://{value}"
    try:
        parts = urlsplit(candidate)
        hostname = parts.hostname
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https", "ftp")
        and bool(hostname)
        and "." in hostname
        and not hostname.startswith(".")
        and not hostname.endswith(".")
    )


def is_iso_date(value: Any) -> bool:
    return isinstance(value, str) and parse_iso_datetime(value) is not None


def parse_iso_datetime(value: str) -> datetime | None:
    """ISO-8601 date or date-time -> naive UTC (``new Date(value)``; date-only = UTC midnight)."""
    try:
        if len(value) == 10:
            return datetime.combine(date.fromisoformat(value), time())
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def enum_message(field: str, values: Iterable[Any]) -> str:
    """class-validator's default ``@IsEnum`` message."""
    return f"{field} must be one of the following values: " + ", ".join(str(v) for v in values)
