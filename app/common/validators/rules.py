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


class ConstraintError(ValueError):
    """The failed constraints of one property. ``str()`` is the REST wording (joined
    with ", "); ``messages`` keeps them apart for transports that join them
    differently (the WebSocket gateway uses "; "). ``ws_messages`` overrides what
    the gateway reports when it differs from REST (nested errors, see chat DTOs)."""

    def __init__(self, messages: list[str], *, ws_messages: list[str] | None = None) -> None:
        super().__init__(", ".join(messages))
        self.messages = messages
        self.ws_messages = messages if ws_messages is None else ws_messages


def check(value: Any, rules: Iterable[Rule]) -> Any:
    failures = [message for predicate, message in rules if not predicate(value)]
    if failures:
        raise ConstraintError(failures)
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


def validation_messages(error: Any, *, ws: bool = False) -> list[str]:
    """class-validator style messages for a pydantic ``ValidationError`` (or
    FastAPI's ``RequestValidationError``) — what ``VALIDATION_ERROR`` reports,
    one entry per failed constraint (so a nested DTO can prefix each of them,
    as Nest's ValidationPipe does).

    ``ws=True`` gives the WebSocket gateway's list instead: unknown properties
    first (class-validator's whitelist check runs before the property checks).
    """
    messages: list[str] = []
    unknown: list[str] = []
    for err in error.errors():
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
        field = ".".join(loc) or "body"
        err_type = err.get("type", "")
        msg = str(err.get("msg", "invalid value"))
        cause = (err.get("ctx") or {}).get("error")
        if err_type == "extra_forbidden":
            (unknown if ws else messages).append(f"property {field} should not exist")
        elif isinstance(cause, ConstraintError):
            messages.extend(cause.ws_messages if ws else cause.messages)
        elif err_type == "value_error" and msg.startswith("Value error, "):
            # Custom DTO validator messages (e.g. EMAIL_IS_INVALID) pass through verbatim.
            messages.append(msg.removeprefix("Value error, "))
        elif err_type == "missing":
            messages.append(f"{field} should not be empty")
        elif err_type == "json_invalid":
            messages.append("Invalid JSON body")
        else:
            messages.append(f"{field}: {msg[0].lower() + msg[1:] if msg else msg}")
    return unknown + messages
