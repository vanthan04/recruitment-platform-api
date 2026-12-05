"""interview_schedules / interview_sessions.

At most one open session (``endedAt IS NULL``) per interview is enforced by the
partial unique index ``interview_sessions_open_unique`` — raw SQL in the Prisma
migration 20261109090000_interview_session, not expressible in either ORM.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow

INTERVIEW_SESSIONS_OPEN_UNIQUE = "interview_sessions_open_unique"


class InterviewStatusColumn(StrEnum):
    SCHEDULED = "SCHEDULED"
    RESCHEDULED = "RESCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


class InterviewScheduleModel(Base):
    __tablename__ = "interview_schedules"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    scheduled_at: Mapped[datetime] = mapped_column("scheduledAt", Timestamp)
    duration_minutes: Mapped[int | None] = mapped_column("durationMinutes", Integer)
    location: Mapped[str | None] = mapped_column(Text)
    meeting_link: Mapped[str | None] = mapped_column("meetingLink", Text)
    # Kept because the schema (Prisma migrations) still has it; no longer used:
    # online interviews are a Google Meet link, there is no in-platform room.
    use_room: Mapped[bool] = mapped_column("useRoom", Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[InterviewStatusColumn] = mapped_column(
        pg_enum(InterviewStatusColumn, "InterviewStatus"), default=InterviewStatusColumn.SCHEDULED
    )
    reminder_sent_at: Mapped[datetime | None] = mapped_column("reminderSentAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    job_application_id: Mapped[str] = mapped_column(
        "jobApplicationId", Text, ForeignKey("job_applications.id", ondelete="CASCADE")
    )
    created_by_id: Mapped[str | None] = mapped_column(
        "createdById", Text, ForeignKey("users.id", ondelete="SET NULL")
    )


class InterviewSessionModel(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    started_at: Mapped[datetime] = mapped_column("startedAt", Timestamp, default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column("endedAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    interview_id: Mapped[str] = mapped_column(
        "interviewId", Text, ForeignKey("interview_schedules.id", ondelete="CASCADE")
    )
    started_by_id: Mapped[str | None] = mapped_column(
        "startedById", Text, ForeignKey("users.id", ondelete="SET NULL")
    )
    # Kept because the schema still has them; monitoring was dropped, never written.
    monitoring_consent_at: Mapped[datetime | None] = mapped_column("monitoringConsentAt", Timestamp)
    monitoring_notice_version: Mapped[str | None] = mapped_column("monitoringNoticeVersion", Text)
