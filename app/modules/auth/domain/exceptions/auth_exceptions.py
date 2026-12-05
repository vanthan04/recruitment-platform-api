"""Auth-module domain exceptions.

Each carries a module-specific ``code`` so clients can branch on it without
parsing the message, while still mapping to the right HTTP status through the
global exception handler (it checks ``isinstance`` against the shared category).
"""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    AuthenticationFailedException,
    DuplicateEntityException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class UserNotFoundException(EntityNotFoundException):
    def __init__(self, identifier: str | None = None) -> None:
        super().__init__("User", identifier, "AUTH_USER_NOT_FOUND")


class InvalidVerificationCodeException(EntityNotFoundException):
    def __init__(self) -> None:
        super().__init__("Verification code", None, "AUTH_INVALID_VERIFICATION_CODE")


class EmailAlreadyRegisteredException(DuplicateEntityException):
    def __init__(self) -> None:
        super().__init__("User", "email", "AUTH_EMAIL_ALREADY_REGISTERED")


class InvalidCredentialsException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__("Email or password is incorrect", "AUTH_INVALID_CREDENTIALS")


class AccountBlockedException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__(
            "This account has been blocked. Contact support for assistance.",
            "AUTH_ACCOUNT_BLOCKED",
        )


class AccountLockedException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__(
            "Too many failed login attempts. Please try again later.", "AUTH_ACCOUNT_LOCKED"
        )


class EmailNotVerifiedException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__("Please verify your email before logging in.", "AUTH_EMAIL_NOT_VERIFIED")


class InvalidOldPasswordException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("Old password is incorrect", "AUTH_INVALID_OLD_PASSWORD")


class InvalidRefreshTokenException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__("Invalid refresh token", "AUTH_INVALID_REFRESH_TOKEN")


class RefreshTokenAccessDeniedException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__("Access denied", "AUTH_REFRESH_ACCESS_DENIED")


class InvalidOrExpiredExchangeCodeException(AuthenticationFailedException):
    def __init__(self) -> None:
        super().__init__(
            "This login code is invalid, expired, or already used", "AUTH_INVALID_EXCHANGE_CODE"
        )
