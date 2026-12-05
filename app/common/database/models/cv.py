"""cvs and cv_analyses (the ai module's structured analysis of one CV)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Double, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY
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


class CvAnalysisStatusColumn(StrEnum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CvAnalysisModel(Base):
    __tablename__ = "cv_analyses"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    cv_id: Mapped[str] = mapped_column(
        "cvId", Text, ForeignKey("cvs.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[CvAnalysisStatusColumn] = mapped_column(
        pg_enum(CvAnalysisStatusColumn, "CvAnalysisStatus"), default=CvAnalysisStatusColumn.PENDING
    )
    summary: Mapped[str | None] = mapped_column(Text)
    # Normalized (trimmed, lowercased) so candidate search can use a plain
    # array-overlap filter against the job's own normalized skill names.
    skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    experience_years: Mapped[float | None] = mapped_column("experienceYears", Double)
    education: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    extracted_text: Mapped[str | None] = mapped_column("extractedText", Text)
    model: Mapped[str | None] = mapped_column(Text)
    analyzed_at: Mapped[datetime | None] = mapped_column("analyzedAt", Timestamp)
    failure_reason: Mapped[str | None] = mapped_column("failureReason", Text)
    processing_started_at: Mapped[datetime | None] = mapped_column("processingStartedAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
