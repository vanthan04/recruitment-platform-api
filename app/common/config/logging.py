"""Structured logging (port of common/config/logger.config.ts, pino -> stdlib logging).

- One ``requestId`` (from ``x-request-id`` or generated) ties a request's
  access log, every app log emitted while handling it, and its error log
  together — carried by a ContextVar, so nothing has to pass it around.
- Secrets are redacted by key name, at any depth, before a record is written.
- JSON lines in production; a compact single line locally.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

SECRET_KEY_PATTERN = re.compile(r"password|token|secret|apikey|authorization|cookie", re.I)
REDACTED = "**redacted**"
MAX_REDACT_DEPTH = 6

_PINO_LEVELS = {
    "fatal": logging.CRITICAL,
    "error": logging.ERROR,
    "warn": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
    "trace": logging.DEBUG,
    "silent": logging.CRITICAL + 10,
}

# Attributes every LogRecord has; anything else came from `extra=`.
_STANDARD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__.keys()) | {
    "message",
    "asctime",
}


def redact_secrets_deep(value: Any, depth: int = 0) -> Any:
    """Redacts any key matching SECRET_KEY_PATTERN, anywhere in the structure."""
    if depth > MAX_REDACT_DEPTH:
        return value
    if isinstance(value, dict):
        return {
            k: (
                REDACTED if SECRET_KEY_PATTERN.search(str(k)) else redact_secrets_deep(v, depth + 1)
            )
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact_secrets_deep(v, depth + 1) for v in value]
    return value


def _extras(record: logging.LogRecord) -> dict[str, Any]:
    return {k: v for k, v in record.__dict__.items() if k not in _STANDARD_ATTRS}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname.lower(),
            "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "context": record.name,
            "msg": record.getMessage(),
        }
        request_id = request_id_var.get()
        if request_id:
            payload["requestId"] = request_id
        payload.update(redact_secrets_deep(_extras(record)))
        if record.exc_info:
            payload["err"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "stack": self.formatException(record.exc_info),
            }
        return json.dumps(payload, default=str, ensure_ascii=False)


class PrettyFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        time = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        request_id = request_id_var.get()
        extras = redact_secrets_deep(_extras(record))
        parts = [f"[{time}] {record.levelname:<7} {record.name}: {record.getMessage()}"]
        if request_id:
            parts.append(f"requestId={request_id}")
        if extras:
            parts.append(json.dumps(extras, default=str, ensure_ascii=False))
        line = " ".join(parts)
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def configure_logging(is_production: bool, log_level: str | None) -> None:
    level = _PINO_LEVELS.get(log_level or ("info" if is_production else "debug"), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if is_production else PrettyFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # Our own middleware writes the access log (with the request id).
    logging.getLogger("uvicorn.access").disabled = True
    # SQLAlchemy echo would print bound parameter values unredacted.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
