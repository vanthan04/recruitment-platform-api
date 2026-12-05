"""Framework-agnostic domain exceptions (port of common/exceptions/domain.exception.ts).

Used in the domain layer to express business-rule violations without
depending on FastAPI. Each subclass accepts an optional ``code`` override so
per-module exceptions (``JOB_NOT_FOUND`` instead of ``ENTITY_NOT_FOUND``)
stay an ``isinstance`` of the shared category, which is what the global
exception handler uses to pick the HTTP status.
"""

from __future__ import annotations


class DomainException(Exception):
    def __init__(self, message: str, code: str = "DOMAIN_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class EntityNotFoundException(DomainException):
    """-> 404"""

    def __init__(
        self, entity_name: str, id: str | None = None, code: str = "ENTITY_NOT_FOUND"
    ) -> None:
        message = f'{entity_name} with id "{id}" not found' if id else f"{entity_name} not found"
        super().__init__(message, code)


class BusinessRuleViolationException(DomainException):
    """-> 400"""

    def __init__(self, message: str, code: str = "BUSINESS_RULE_VIOLATION") -> None:
        super().__init__(message, code)


class DuplicateEntityException(DomainException):
    """-> 409"""

    def __init__(
        self, entity_name: str, field: str | None = None, code: str = "DUPLICATE_ENTITY"
    ) -> None:
        message = (
            f"{entity_name} with this {field} already exists"
            if field
            else f"{entity_name} already exists"
        )
        super().__init__(message, code)


class UnauthorizedDomainException(DomainException):
    """-> 403: an authenticated user acting on something they don't own/control."""

    def __init__(
        self,
        message: str | None = None,
        code: str | None = None,
    ) -> None:
        super().__init__(
            message or "You are not authorized to perform this action",
            code or "UNAUTHORIZED_ACTION",
        )


class AuthenticationFailedException(DomainException):
    """-> 401: no valid session/credentials (bad login, blocked account, reused refresh token)."""

    def __init__(
        self, message: str = "Authentication failed", code: str = "AUTHENTICATION_FAILED"
    ) -> None:
        super().__init__(message, code)


class ExternalServiceException(DomainException):
    """-> 503: a dependency this app doesn't control failed; retryable later."""

    def __init__(self, message: str, code: str = "EXTERNAL_SERVICE_ERROR") -> None:
        super().__init__(message, code)
