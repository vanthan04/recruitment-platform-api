from __future__ import annotations

from typing import Any

from app.modules.user.application.dto.user_response_dto import (
    ProfileResponseDto,
    UserResponseDto,
)
from app.modules.user.domain.entities.user import User


class UserResponseMapper:
    @staticmethod
    def to_dto(user: User) -> UserResponseDto:
        fields: dict[str, Any] = {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "status": user.status,
            "company_id": user.company_id,
            "google_id": user.google_id,
            "facebook_id": user.facebook_id,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
        }
        if user.profile:
            p = user.profile
            fields["profile"] = ProfileResponseDto(
                full_name=p.full_name,
                birth_date=p.birth_date,
                gender=p.gender,
                phone_number=p.phone_number,
                avatar_url=p.avatar_url,
                headline=p.headline,
                summary=p.summary,
            )
        # `profile` stays *unset* (omitted from JSON) when the user has none.
        return UserResponseDto(**fields)

    @staticmethod
    def to_dto_list(users: list[User]) -> list[UserResponseDto]:
        return [UserResponseMapper.to_dto(u) for u in users]
