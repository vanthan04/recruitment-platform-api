from __future__ import annotations

from datetime import date, datetime, time

import phonenumbers
from pydantic import field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.dtos.page_options import PageOptionsDto
from app.common.enums.gender import Gender
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.utils.time import to_naive_utc
from app.common.validators.rules import is_url


class AdminListUsersDto(PageOptionsDto):
    pass


class AdminUpdateUserStatusDto(RequestDto):
    status: UserStatus | None = None
    role: UserRole | None = None


class UpdateProfileDto(RequestDto):
    full_name: str | None = None
    phone_number: str | None = None
    gender: Gender | None = None
    # ISO-8601 date or date-time string, e.g. "1990-01-01".
    birth_date: datetime | None = None
    # URL returned by POST /files/upload?folder=avatars — external URLs are rejected
    # by the handler (see update_profile_command.py).
    avatar_url: str | None = None

    @field_validator("phone_number")
    @classmethod
    def _vn_phone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            parsed = phonenumbers.parse(value, "VN")
        except phonenumbers.NumberParseException:
            raise ValueError("phoneNumber must be a valid phone number") from None
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("phoneNumber must be a valid phone number")
        return value

    @field_validator("birth_date", mode="before")
    @classmethod
    def _iso_date(cls, value: object) -> object:
        if value is None:
            return value
        if not isinstance(value, str):
            raise ValueError("birthDate must be a valid ISO 8601 date string")
        try:
            if len(value) == 10:
                return datetime.combine(date.fromisoformat(value), time())
            return to_naive_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))
        except ValueError:
            raise ValueError("birthDate must be a valid ISO 8601 date string") from None

    @field_validator("avatar_url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not is_url(value):
            raise ValueError("avatarUrl must be a URL address")
        return value
