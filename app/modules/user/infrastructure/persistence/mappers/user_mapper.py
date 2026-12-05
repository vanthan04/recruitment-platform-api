from __future__ import annotations

from app.common.database.models import ProfileModel, UserModel
from app.common.enums.user_role import UserRole
from app.modules.user.domain.entities.profile import Profile
from app.modules.user.domain.entities.user import User


class ProfileMapper:
    @staticmethod
    def to_domain(raw: ProfileModel | None) -> Profile | None:
        if raw is None:
            return None
        return Profile(
            id=raw.id,
            full_name=raw.full_name,
            headline=raw.headline,
            summary=raw.summary,
            birth_date=raw.birth_date,
            gender=raw.gender,
            phone_number=raw.phone_number,
            avatar_url=raw.avatar_url,
            user_id=raw.user_id,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )


class UserMapper:
    """Fed by every repository read/write, all of which load ``profile`` and ``role_ref``."""

    @staticmethod
    def to_domain(raw: UserModel | None) -> User | None:
        if raw is None:
            return None
        return User(
            id=raw.id,
            email=raw.email,
            password=raw.password,
            google_id=raw.google_id,
            facebook_id=raw.facebook_id,
            role=UserRole(raw.role_ref.name),
            status=raw.status,
            company_id=raw.company_id,
            profile=ProfileMapper.to_domain(raw.profile),
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )
