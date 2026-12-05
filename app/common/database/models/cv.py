"""cvs — read by the application module; the cv module itself is not ported yet."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


class CvStatusColumn(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"


class CvFileTypeColumn(StrEnum):
    PDF = "PDF"
    DOC = "DOC"
    DOCX = "DOCX"


class CvModel(Base):
    __tablename__ = "cvs"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    original_name: Mapped[str] = mapped_column("originalName", Text)
    file_type: Mapped[CvFileTypeColumn] = mapped_column(
        "fileType", pg_enum(CvFileTypeColumn, "CvFileType")
    )
    mime_type: Mapped[str] = mapped_column("mimeType", Text)
    file_size: Mapped[int] = mapped_column("fileSize", Integer)
    file_key: Mapped[str] = mapped_column("fileKey", Text)
    status: Mapped[CvStatusColumn] = mapped_column(
        pg_enum(CvStatusColumn, "CvStatus"), default=CvStatusColumn.PUBLISHED
    )
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column("deletedAt", Timestamp)
