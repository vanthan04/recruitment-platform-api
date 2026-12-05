"""notifications — in-app notifications per user."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


class NotificationTypeColumn(StrEnum):
    NEW_APPLICATION = "NEW_APPLICATION"
    APPLICATION_STATUS_CHANGED = "APPLICATION_STATUS_CHANGED"
    NEW_MESSAGE = "NEW_MESSAGE"


class NotificationModel(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    type: Mapped[NotificationTypeColumn] = mapped_column(
        pg_enum(NotificationTypeColumn, "NotificationType")
    )
    title: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    read_at: Mapped[datetime | None] = mapped_column("readAt", Timestamp)
    # none_as_null: a Python None is SQL NULL (as Prisma writes it), not JSON 'null'.
    metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column(
        "userId", Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
