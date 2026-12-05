from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.utils.time import utcnow


class RefreshTokenModel(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    token_hash: Mapped[str] = mapped_column("tokenHash", Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column("expiresAt", Timestamp)
    revoked_at: Mapped[datetime | None] = mapped_column("revokedAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))


class OauthLoginCodeModel(Base):
    __tablename__ = "oauth_login_codes"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    code_hash: Mapped[str] = mapped_column("codeHash", Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column("expiresAt", Timestamp)
    used_at: Mapped[datetime | None] = mapped_column("usedAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))


class VerificationTokenModel(Base):
    __tablename__ = "verification_tokens"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    token_hash: Mapped[str] = mapped_column("tokenHash", Text, unique=True)
    type: Mapped[VerificationTokenType] = mapped_column(
        pg_enum(VerificationTokenType, "VerificationTokenType")
    )
    expires_at: Mapped[datetime] = mapped_column("expiresAt", Timestamp)
    used_at: Mapped[datetime | None] = mapped_column("usedAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))
