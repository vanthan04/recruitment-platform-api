"""job_applications / application_status_histories / application_notes."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


# Persistence-side copy of the domain value object (the domain enum lives in
# modules/application/domain and must not depend on this file).
class ApplicationStatusColumn(StrEnum):
    APPLIED = "APPLIED"
    SCREENING = "SCREENING"
    SHORTLISTED = "SHORTLISTED"
    INTERVIEW = "INTERVIEW"
    OFFER = "OFFER"
    HIRED = "HIRED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


_STATUS = pg_enum(ApplicationStatusColumn, "ApplicationStatus")


class JobApplicationModel(Base):
    __tablename__ = "job_applications"
    __table_args__ = (UniqueConstraint("userId", "jobId"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[ApplicationStatusColumn] = mapped_column(
        _STATUS, default=ApplicationStatusColumn.APPLIED
    )
    cover_letter: Mapped[str | None] = mapped_column("coverLetter", Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    user_id: Mapped[str] = mapped_column(
        "userId", Text, ForeignKey("users.id", ondelete="RESTRICT")
    )
    job_id: Mapped[str] = mapped_column("jobId", Text, ForeignKey("jobs.id", ondelete="CASCADE"))
    cv_id: Mapped[str | None] = mapped_column(
        "cvId", Text, ForeignKey("cvs.id", ondelete="SET NULL")
    )
    # Recruiter-private star: written on its own by the annotation repository.
    starred_at: Mapped[datetime | None] = mapped_column("starredAt", Timestamp)


class ApplicationStatusHistoryModel(Base):
    __tablename__ = "application_status_histories"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    from_status: Mapped[ApplicationStatusColumn | None] = mapped_column("fromStatus", _STATUS)
    to_status: Mapped[ApplicationStatusColumn] = mapped_column("toStatus", _STATUS)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    application_id: Mapped[str] = mapped_column(
        "applicationId", Text, ForeignKey("job_applications.id", ondelete="CASCADE")
    )
    changed_by_id: Mapped[str | None] = mapped_column(
        "changedById", Text, ForeignKey("users.id", ondelete="SET NULL")
    )


class ApplicationNoteModel(Base):
    __tablename__ = "application_notes"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    application_id: Mapped[str] = mapped_column(
        "applicationId", Text, ForeignKey("job_applications.id", ondelete="CASCADE")
    )
    author_id: Mapped[str | None] = mapped_column(
        "authorId", Text, ForeignKey("users.id", ondelete="SET NULL")
    )
