"""saved_searches — a candidate's saved job search, mailed as a daily digest."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.models.job import EmploymentTypeColumn, WorkModeColumn
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


class SavedSearchModel(Base):
    __tablename__ = "saved_searches"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    keyword: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[str | None] = mapped_column("categoryId", Text)
    employment_type: Mapped[EmploymentTypeColumn | None] = mapped_column(
        "employmentType", pg_enum(EmploymentTypeColumn, "EmploymentType")
    )
    work_mode: Mapped[WorkModeColumn | None] = mapped_column(
        "workMode", pg_enum(WorkModeColumn, "WorkMode")
    )
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    user_id: Mapped[str] = mapped_column("userId", Text, ForeignKey("users.id", ondelete="CASCADE"))
