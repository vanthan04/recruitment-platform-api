from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.database.database import Base
from app.common.database.models.rbac import RoleModel
from app.common.database.types import Timestamp, pg_enum
from app.common.enums.gender import Gender
from app.common.enums.user_status import UserStatus
from app.common.utils.time import utcnow


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    # Nullable — social-login users never set one.
    password: Mapped[str | None] = mapped_column(Text)
    google_id: Mapped[str | None] = mapped_column("googleId", Text, unique=True)
    facebook_id: Mapped[str | None] = mapped_column("facebookId", Text, unique=True)
    # roleId/roleRef is the single source of truth for a user's role.
    role_id: Mapped[str] = mapped_column("roleId", Text, ForeignKey("roles.id"))
    status: Mapped[UserStatus] = mapped_column(
        pg_enum(UserStatus, "UserStatus"), default=UserStatus.PENDING
    )
    company_id: Mapped[str | None] = mapped_column("companyId", Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )

    role_ref: Mapped[RoleModel] = relationship(lazy="raise")
    profile: Mapped[ProfileModel | None] = relationship(
        back_populates="user", uselist=False, lazy="raise"
    )


class ProfileModel(Base):
    __tablename__ = "user_profiles"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    full_name: Mapped[str] = mapped_column("fullName", Text)
    headline: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    birth_date: Mapped[datetime | None] = mapped_column("birthDate", Timestamp)
    gender: Mapped[Gender | None] = mapped_column(pg_enum(Gender, "Gender"))
    phone_number: Mapped[str | None] = mapped_column("phoneNumber", Text)
    avatar_url: Mapped[str | None] = mapped_column("avatarUrl", Text)
    user_id: Mapped[str] = mapped_column(
        "userId", Text, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )

    user: Mapped[UserModel] = relationship(back_populates="profile", lazy="raise")
