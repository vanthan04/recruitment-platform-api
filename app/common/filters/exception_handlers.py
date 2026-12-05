"""Global exception handling (port of common/filters/http-exception.filter.ts).

Every failure leaves as the same envelope:
``{"success": false, "message", "code", "metadata": {"requestId"}, "timestamp"}``.
Status resolution is identical to the NestJS filter:

- HttpException -> its status, code ``HTTP_ERROR`` (``VALIDATION_ERROR`` for request validation)
- DomainException -> by category (404/401/403/409/400/503), code = the exception's own code
- unique violation -> 409 ``DUPLICATE_ENTITY``; row gone -> 404;
  foreign key -> 400 ``INVALID_REFERENCE``
- anything else -> 500, and a 5xx body never echoes the real message (it is logged instead).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.common.database.errors import (
    FOREIGN_KEY_VIOLATION,
    UNIQUE_VIOLATION,
    RecordNotFoundError,
    sqlstate,
)
from app.common.dtos.api_response import ApiJSONResponse, ApiResponse
from app.common.exceptions.domain_exception import (
    AuthenticationFailedException,
    BusinessRuleViolationException,
    DomainException,
    DuplicateEntityException,
    EntityNotFoundException,
    ExternalServiceException,
    UnauthorizedDomainException,
)
from app.common.exceptions.http_exception import HttpException, TooManyRequestsException

logger = logging.getLogger("GlobalExceptionFilter")


def map_domain_exception_to_status(exc: DomainException) -> int:
    # Order matters: a subclass is checked before a broader category.
    if isinstance(exc, EntityNotFoundException):
        return 404
    if isinstance(exc, AuthenticationFailedException):
        return 401
    if isinstance(exc, UnauthorizedDomainException):
        return 403
    if isinstance(exc, DuplicateEntityException):
        return 409
    if isinstance(exc, BusinessRuleViolationException):
        return 400
    if isinstance(exc, ExternalServiceException):
        return 503
    return 400


def _validation_messages(exc: RequestValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
        field = ".".join(loc) or "body"
        err_type = err.get("type", "")
        msg = str(err.get("msg", "invalid value"))
        if err_type == "extra_forbidden":
            messages.append(f"property {field} should not exist")
        elif err_type == "value_error" and msg.startswith("Value error, "):
            # Custom DTO validator messages (e.g. EMAIL_IS_INVALID) pass through verbatim.
            messages.append(msg.removeprefix("Value error, "))
        elif err_type == "missing":
            messages.append(f"{field} should not be empty")
        elif err_type == "json_invalid":
            messages.append("Invalid JSON body")
        else:
            messages.append(f"{field}: {msg[0].lower() + msg[1:] if msg else msg}")
    return messages


def _resolve(request: Request, exc: BaseException) -> tuple[int, str, str, dict]:
    status, message, code, headers = 500, "Internal server error", "INTERNAL_SERVER_ERROR", {}

    if isinstance(exc, RequestValidationError):
        status, code = 400, "VALIDATION_ERROR"
        message = ", ".join(_validation_messages(exc))
    elif isinstance(exc, HttpException):
        status, code = exc.status_code, "HTTP_ERROR"
        message = exc.message if isinstance(exc.message, str) else ", ".join(exc.message)
        if isinstance(exc, TooManyRequestsException):
            headers["Retry-After"] = str(exc.retry_after_seconds)
    elif isinstance(exc, StarletteHTTPException):
        code = "HTTP_ERROR"
        if exc.status_code in (404, 405):
            # Express/Nest wording for an unmatched route (Nest never answers 405).
            status, message = 404, f"Cannot {request.method} {request.url.path}"
        else:
            status, message = exc.status_code, str(exc.detail)
    elif isinstance(exc, DomainException):
        status, message, code = map_domain_exception_to_status(exc), exc.message, exc.code
    elif isinstance(exc, IntegrityError):
        state = sqlstate(exc)
        if state == UNIQUE_VIOLATION:
            # A check-then-insert race the DB's own unique constraint caught.
            status, code = 409, "DUPLICATE_ENTITY"
            message = "A record with this value already exists"
        elif state == FOREIGN_KEY_VIOLATION:
            # A referenced id that passed shape validation but doesn't exist.
            status, code = 400, "INVALID_REFERENCE"
            message = "One or more referenced ids do not exist"
        else:
            message = str(exc)
    elif isinstance(exc, RecordNotFoundError):
        status, code = 404, "ENTITY_NOT_FOUND"
        message = "The requested record no longer exists"
    else:
        message = str(exc) or message

    return status, message, code, headers


async def handle_exception(request: Request, exc: Exception) -> ApiJSONResponse:
    request_id = getattr(request.state, "request_id", None)
    status, message, code, headers = _resolve(request, exc)

    log_extra = {
        "code": code,
        "path": str(request.url.path),
        "method": request.method,
        "statusCode": status,
    }
    if status >= 500:
        logger.error(message, extra=log_extra, exc_info=exc)
    else:
        logger.warning(message, extra=log_extra)

    # The log above keeps the real message; a 5xx body never echoes it.
    client_message = "Internal server error" if status >= 500 else message
    client_code = "INTERNAL_SERVER_ERROR" if status >= 500 else code
    body = ApiResponse.fail(client_message, client_code, metadata={"requestId": request_id})
    return ApiJSONResponse(body, status_code=status, headers=headers or None)


def register_exception_handlers(app: FastAPI) -> None:
    # Any other exception is answered by RequestContextMiddleware through
    # handle_exception (so it still carries the request id).
    for exc_type in (
        RequestValidationError,
        HttpException,
        StarletteHTTPException,
        DomainException,
        IntegrityError,
        RecordNotFoundError,
    ):
        app.add_exception_handler(exc_type, handle_exception)  # type: ignore[arg-type]
