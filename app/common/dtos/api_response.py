"""The response envelope every endpoint returns (port of common/dtos/api-response.ts).

    {"success": true, "message": "...", "code": "SUCCESS", "data": ..., "metadata": {...},
     "timestamp": "2026-01-31T09:05:00.123Z"}

Same keys, same order and same "absent vs null" behavior as the NestJS API:
a value left *undefined* is omitted from the JSON, an explicit ``None`` is
sent as ``null`` (``ApiResponse.ok(None, "...")`` -> ``"data": null``).
"""

from __future__ import annotations

import enum
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from starlette.responses import JSONResponse

from app.common.utils.time import to_iso_z, utcnow


class _Undefined:
    _instance: _Undefined | None = None

    def __new__(cls) -> _Undefined:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNDEFINED"

    def __bool__(self) -> bool:
        return False


UNDEFINED: Any = _Undefined()


@dataclass
class ResponseDto:
    success: bool
    message: str
    code: str | None = None
    data: Any = UNDEFINED
    metadata: Any = UNDEFINED
    timestamp: datetime = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"success": self.success, "message": self.message}
        if self.code is not None:
            out["code"] = self.code
        if self.data is not UNDEFINED:
            out["data"] = self.data
        if self.metadata is not UNDEFINED and self.metadata is not None:
            out["metadata"] = self.metadata
        out["timestamp"] = self.timestamp
        return out


class ApiResponse:
    """Every controller builds its response through ``ok``/``fail``."""

    @staticmethod
    def ok(
        data: Any = UNDEFINED,
        message: str = "",
        metadata: dict[str, Any] | None = None,
        code: str | None = None,
    ) -> ResponseDto:
        return ResponseDto(
            success=True,
            message=message,
            code=code or "SUCCESS",
            data=data,
            metadata=metadata if metadata is not None else UNDEFINED,
        )

    @staticmethod
    def fail(
        message: str,
        code: str = "ERROR",
        data: Any = UNDEFINED,
        metadata: dict[str, Any] | None = None,
    ) -> ResponseDto:
        return ResponseDto(
            success=False,
            message=message,
            code=code,
            data=data,
            metadata=metadata if metadata is not None else UNDEFINED,
        )


def to_jsonable(value: Any) -> Any:
    """JSON-ready value with the NestJS wire formats (ISO-8601 ``…sssZ`` dates, enum values,
    camelCase pydantic aliases, fields never set left out)."""
    if isinstance(value, ResponseDto):
        return to_jsonable(value.to_dict())
    if isinstance(value, BaseModel):
        return to_jsonable(value.model_dump(by_alias=True, exclude_unset=True, mode="python"))
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items() if v is not UNDEFINED}
    if isinstance(value, list | tuple | set):
        return [to_jsonable(v) for v in value]
    if isinstance(value, datetime):
        return to_iso_z(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, Decimal):
        return float(value)
    return value


class ApiJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        return json.dumps(
            to_jsonable(content), ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
