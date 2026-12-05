from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.common.domain.unset import UNSET
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus


@dataclass(kw_only=True)
class CreateUserOptions:
    """Fields left ``UNSET`` are not written (``undefined`` in NestJS)."""

    id: str | None = UNSET
    email: str
    password: str | None = UNSET
    full_name: str | None = UNSET
    role: UserRole | None = UNSET
    status: UserStatus | None = UNSET
    google_id: str | None = UNSET
    facebook_id: str | None = UNSET


@dataclass
class AuthUserRecord:
    """Local, auth-scoped shape — only the fields auth flows touch (no leaked user entity)."""

    id: str
    email: str
    role: UserRole
    status: UserStatus
    password: str | None = None


class IAuthUserRepositoryPort(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> AuthUserRecord | None: ...

    @abstractmethod
    async def find_by_email(self, email: str) -> AuthUserRecord | None: ...

    @abstractmethod
    async def find_by_google_id(self, google_id: str) -> AuthUserRecord | None: ...

    @abstractmethod
    async def find_by_facebook_id(self, facebook_id: str) -> AuthUserRecord | None: ...

    @abstractmethod
    async def exists_by_email(self, email: str) -> bool: ...

    @abstractmethod
    async def save(self, data: CreateUserOptions) -> AuthUserRecord: ...
