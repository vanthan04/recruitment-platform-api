"""bookmarks — a candidate's saved jobs, unique per (userId, jobId)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp
from app.common.utils.time import utcnow


class BookmarkModel(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("userId", "jobId"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))
    job_id: Mapped[str] = mapped_column("jobId", Text, ForeignKey("jobs.id", ondelete="CASCADE"))
