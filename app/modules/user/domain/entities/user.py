from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.modules.user.domain.entities.profile import Profile


@dataclass(kw_only=True)
class User(BaseEntity):
    email: str
    role: UserRole
    status: UserStatus
    password: str | None = None
    google_id: str | None = None
    facebook_id: str | None = None
    company_id: str | None = None
    profile: Profile | None = None

    def change_status(self, new_status: UserStatus) -> None:
        self.status = new_status

    def change_role(self, new_role: UserRole) -> None:
        self.role = new_role
