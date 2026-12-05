from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.common.enums.gender import Gender
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus


class ProfileResponseDto(ResponseModel):
    full_name: str
    birth_date: datetime | None = None
    gender: Gender | None = None
    phone_number: str | None = None
    avatar_url: str | None = None
    headline: str | None = None
    summary: str | None = None


class UserResponseDto(ResponseModel):
    id: str
    email: str
    role: UserRole
    status: UserStatus
    company_id: str | None = None
    google_id: str | None
    facebook_id: str | None
    profile: ProfileResponseDto | None = None
    created_at: datetime
    updated_at: datetime
