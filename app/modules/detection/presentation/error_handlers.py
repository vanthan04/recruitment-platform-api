"""One error shape for every detection failure:
``{"success": false, "error": {"code", "message"}}`` (the API the detection
service always had; deliberately not the main API envelope)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.modules.detection.domain.exceptions.detection_exceptions import (
    DetectionException,
    DetectorBusyException,
    InvalidMediaException,
    MediaTooLargeException,
    ModelUnavailableException,
    UnsupportedMediaTypeException,
)

logger = logging.getLogger(__name__)

_STATUS: list[tuple[type[DetectionException], int]] = [
    (InvalidMediaException, 400),
    (MediaTooLargeException, 413),
    (UnsupportedMediaTypeException, 415),
    (ModelUnavailableException, 503),
    (DetectorBusyException, 503),
]


class ServiceError(Exception):
    """Presentation-level failure with an explicit status (auth, request size)."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def error_body(code: str, message: str) -> dict:
    return {"success": False, "error": {"code": code, "message": message}}


def status_for(exc: DetectionException) -> int:
    for exc_type, status in _STATUS:
        if isinstance(exc, exc_type):
            return status
    return 400


def register_detection_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DetectionException)
    async def _detection_error(_: Request, exc: DetectionException) -> JSONResponse:
        return JSONResponse(status_code=status_for(exc), content=error_body(exc.code, exc.message))

    @app.exception_handler(ServiceError)
    async def _service_error(_: Request, exc: ServiceError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Field names only: never echo submitted values (could be image bytes).
        fields = sorted({".".join(str(p) for p in err.get("loc", [])) for err in exc.errors()})
        return JSONResponse(
            status_code=422,
            content=error_body("VALIDATION_ERROR", f"Invalid request: {', '.join(fields)}"),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content=error_body("HTTP_ERROR", str(exc.detail))
        )

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content=error_body("INTERNAL_ERROR", "Internal error"))
