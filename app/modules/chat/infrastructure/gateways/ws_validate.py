"""Validation and safe error messages for the WebSocket transport.

The REST path gets input validation from FastAPI + the DTOs; every gateway
handler calls ``validate_ws_payload`` itself so a malformed, oversized or
wrong-typed payload never reaches the command bus.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from app.common.exceptions.domain_exception import DomainException
from app.common.validators.rules import validation_messages


class WsValidationException(Exception):
    """A validation failure that is safe to report back to the client verbatim."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def validate_ws_payload[T: BaseModel](model: type[T], plain: Any) -> T:
    try:
        return model.model_validate(plain if isinstance(plain, dict) else {})
    except ValidationError as error:
        messages = validation_messages(error, ws=True)
        raise WsValidationException("; ".join(messages) or "Invalid payload") from None


def get_safe_error_message(error: BaseException) -> str:
    """Only known-safe exceptions get their message echoed to a socket: a
    DomainException was written as a user-facing message, a validation failure
    only holds constraint text. Anything else (a DB error, a TypeError) gets a
    generic message, as the REST error filter does."""
    if isinstance(error, DomainException):
        return error.message
    if isinstance(error, WsValidationException):
        return error.message
    return "Something went wrong, please try again"
