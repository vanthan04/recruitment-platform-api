"""Auth request DTOs.

Every check below lists the class-validator decorators of the NestJS DTO
bottom-up (their registration order), so a failed request reports the same
messages in the same order (see ``common/validators/rules.py``).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.enums.user_role import UserRole
from app.common.validators.password_strength import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    STRONG_PASSWORD_MESSAGE,
    is_strong_password,
)
from app.common.validators.rules import (
    check,
    is_email,
    is_in,
    is_not_empty,
    is_string,
    max_length,
    min_length,
    normalize_email,
)

PUBLIC_REGISTRATION_ROLES = (UserRole.CANDIDATE, UserRole.RECRUITER)


def _required() -> Any:
    # A missing property runs the same checks as an empty one (@IsNotEmpty's message).
    return Field(default=None, validate_default=True)


def _login_email(value: Any) -> Any:
    return check(
        normalize_email(value),
        [(is_not_empty, "EMAIL_IS_REQUIRED"), (is_email, "EMAIL_IS_INVALID")],
    )


class RegisterRequestDto(RequestDto):
    email: str = _required()
    password: str = _required()
    full_name: str = _required()
    role: UserRole = _required()

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, value: Any) -> Any:
        return _login_email(value)

    @field_validator("password", mode="before")
    @classmethod
    def _password(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_strong_password, STRONG_PASSWORD_MESSAGE),
                (max_length(PASSWORD_MAX_LENGTH), "PASSWORD_TOO_LONG"),
                (min_length(PASSWORD_MIN_LENGTH), "PASSWORD_MIN_LENGTH"),
                (is_not_empty, "PASSWORD_IS_REQUIRED"),
            ],
        )

    @field_validator("full_name", mode="before")
    @classmethod
    def _full_name(cls, value: Any) -> Any:
        return check(
            value,
            [(is_string, "fullName must be a string"), (is_not_empty, "FULLNAME_IS_REQUIRED")],
        )

    @field_validator("role", mode="before")
    @classmethod
    def _role(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_not_empty, "role should not be empty"),
                (
                    is_in([r.value for r in PUBLIC_REGISTRATION_ROLES]),
                    "Public registration only supports CANDIDATE or RECRUITER",
                ),
                (
                    is_in([r.value for r in UserRole]),
                    "role must be one of the following values: "
                    + ", ".join(r.value for r in UserRole),
                ),
            ],
        )


class LoginRequestDto(RequestDto):
    email: str = _required()
    password: str = _required()

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, value: Any) -> Any:
        return _login_email(value)

    @field_validator("password", mode="before")
    @classmethod
    def _password(cls, value: Any) -> Any:
        return check(
            value,
            [
                (max_length(PASSWORD_MAX_LENGTH), "PASSWORD_TOO_LONG"),
                (is_not_empty, "PASSWORD_IS_REQUIRED"),
            ],
        )


class VerifyEmailDto(RequestDto):
    code: str = _required()

    @field_validator("code", mode="before")
    @classmethod
    def _code(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_not_empty, "Verification code must not be empty"),
                (is_string, "code must be a string"),
            ],
        )


class ForgotPasswordDto(RequestDto):
    email: str = _required()

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, value: Any) -> Any:
        return check(
            normalize_email(value),
            [(is_not_empty, "Email must not be empty"), (is_email, "Invalid email")],
        )


class ResetPasswordDto(RequestDto):
    code: str = _required()
    new_password: str = _required()

    @field_validator("code", mode="before")
    @classmethod
    def _code(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_not_empty, "Verification code must not be empty"),
                (is_string, "code must be a string"),
            ],
        )

    @field_validator("new_password", mode="before")
    @classmethod
    def _new_password(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_not_empty, "Password must not be empty"),
                (is_strong_password, STRONG_PASSWORD_MESSAGE),
                (max_length(PASSWORD_MAX_LENGTH), "PASSWORD_TOO_LONG"),
                (
                    min_length(PASSWORD_MIN_LENGTH),
                    f"Password must be at least {PASSWORD_MIN_LENGTH} characters",
                ),
                (is_string, "newPassword must be a string"),
            ],
        )


class ChangePasswordDto(RequestDto):
    old_password: str = _required()
    new_password: str = _required()

    @field_validator("old_password", mode="before")
    @classmethod
    def _old_password(cls, value: Any) -> Any:
        return check(
            value,
            [
                (max_length(PASSWORD_MAX_LENGTH), "PASSWORD_TOO_LONG"),
                (is_not_empty, "Old password must not be empty"),
                (is_string, "oldPassword must be a string"),
            ],
        )

    @field_validator("new_password", mode="before")
    @classmethod
    def _new_password(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_not_empty, "New password must not be empty"),
                (is_strong_password, STRONG_PASSWORD_MESSAGE),
                (max_length(PASSWORD_MAX_LENGTH), "PASSWORD_TOO_LONG"),
                (
                    min_length(PASSWORD_MIN_LENGTH),
                    f"New password must be at least {PASSWORD_MIN_LENGTH} characters",
                ),
                (is_string, "newPassword must be a string"),
            ],
        )


class RefreshTokenDto(RequestDto):
    refresh_token: str = _required()

    @field_validator("refresh_token", mode="before")
    @classmethod
    def _refresh_token(cls, value: Any) -> Any:
        return check(
            value,
            [
                (is_string, "refreshToken must be a string"),
                (is_not_empty, "refreshToken should not be empty"),
            ],
        )


class SocialExchangeDto(RequestDto):
    code: str = _required()

    @field_validator("code", mode="before")
    @classmethod
    def _code(cls, value: Any) -> Any:
        return check(
            value,
            [(is_string, "code must be a string"), (is_not_empty, "code should not be empty")],
        )
