from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.unset import UNSET
from app.common.enums.gender import Gender
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.modules.user.domain.entities.user import User


@dataclass(kw_only=True)
class ProfilePatch:
    full_name: str | None = UNSET
    phone_number: str | None = UNSET
    gender: Gender | None = UNSET
    birth_date: datetime | None = UNSET
    avatar_url: str | None = UNSET
    headline: str | None = UNSET
    summary: str | None = UNSET


@dataclass(kw_only=True)
class UserPatch:
    """What ``IUserRepository.save`` writes. With ``id`` it updates only the fields
    that are set; without, it creates the user (+ profile)."""

    id: str | None = UNSET
    email: str | None = UNSET
    password: str | None = UNSET
    google_id: str | None = UNSET
    facebook_id: str | None = UNSET
    role: UserRole | None = UNSET
    status: UserStatus | None = UNSET
    profile: ProfilePatch | None = UNSET

    @classmethod
    def from_user(cls, user: User) -> UserPatch:
        """Every field of a loaded entity (what ``save(user)`` meant in NestJS)."""
        profile = user.profile
        return cls(
            id=user.id,
            email=user.email,
            password=user.password,
            google_id=user.google_id,
            facebook_id=user.facebook_id,
            role=user.role,
            status=user.status,
            profile=(
                ProfilePatch(
                    full_name=profile.full_name,
                    phone_number=profile.phone_number,
                    gender=profile.gender,
                    birth_date=profile.birth_date,
                    avatar_url=profile.avatar_url,
                    headline=profile.headline,
                    summary=profile.summary,
                )
                if profile
                else UNSET
            ),
        )


@dataclass
class PaginatedUsers:
    users: list[User] = field(default_factory=list)
    total: int = 0


class IUserRepository(ABC):
    @abstractmethod
    async def find_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def find_by_id(self, id: str) -> User | None: ...

    @abstractmethod
    async def find_by_id_with_profile(self, id: str) -> User | None: ...

    @abstractmethod
    async def find_many_by_ids_with_profile(self, ids: list[str]) -> list[User]: ...

    @abstractmethod
    async def find_by_google_id(self, google_id: str) -> User | None: ...

    @abstractmethod
    async def find_by_facebook_id(self, facebook_id: str) -> User | None: ...

    @abstractmethod
    async def exists_by_email(self, email: str) -> bool: ...

    @abstractmethod
    async def save(self, data: UserPatch) -> User: ...

    @abstractmethod
    async def update_profile(self, user_id: str, profile: ProfilePatch) -> None: ...

    @abstractmethod
    async def find_all_paginated(self, page: int, limit: int) -> PaginatedUsers: ...

    @abstractmethod
    async def count_active_admins(self) -> int:
        """Used to block a self-lockout: refuse to block/demote the last one."""
