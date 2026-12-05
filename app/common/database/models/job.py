from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


# Persistence-side copies of the job value objects (the domain enums live in
# modules/job/domain and must not depend on this file).
class JobStatusColumn(StrEnum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class EmploymentTypeColumn(StrEnum):
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"
    INTERNSHIP = "INTERNSHIP"


class WorkModeColumn(StrEnum):
    ONSITE = "ONSITE"
    HYBRID = "HYBRID"
    REMOTE = "REMOTE"


class JobLevelColumn(StrEnum):
    INTERN = "INTERN"
    FRESHER = "FRESHER"
    JUNIOR = "JUNIOR"
    MIDDLE = "MIDDLE"
    SENIOR = "SENIOR"
    MANAGER = "MANAGER"


class JobModel(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    # GIN trigram indexes back ILIKE '%keyword%' on title/description (raw-SQL migration).
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[EmploymentTypeColumn] = mapped_column(
        "employmentType", pg_enum(EmploymentTypeColumn, "EmploymentType")
    )
    work_mode: Mapped[WorkModeColumn] = mapped_column(
        "workMode", pg_enum(WorkModeColumn, "WorkMode")
    )
    level: Mapped[JobLevelColumn | None] = mapped_column(pg_enum(JobLevelColumn, "JobLevel"))
    status: Mapped[JobStatusColumn] = mapped_column(pg_enum(JobStatusColumn, "JobStatus"))
    view_count: Mapped[int] = mapped_column("viewCount", Integer, default=0)
    salary_min: Mapped[int | None] = mapped_column("salaryMin", Integer)
    salary_max: Mapped[int | None] = mapped_column("salaryMax", Integer)
    currency: Mapped[str] = mapped_column(Text, default="VND")
    requirements: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    benefits: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    working_hours: Mapped[list[str]] = mapped_column("workingHours", ARRAY(Text), default=list)
    expires_at: Mapped[datetime | None] = mapped_column("expiresAt", Timestamp)
    posted_by_id: Mapped[str] = mapped_column("postedById", Text, ForeignKey("users.id"))
    company_id: Mapped[str] = mapped_column(
        "companyId", Text, ForeignKey("companies.id", ondelete="CASCADE")
    )
    category_id: Mapped[str | None] = mapped_column("categoryId", Text, ForeignKey("categories.id"))
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column("deletedAt", Timestamp)


class JobSkillModel(Base):
    __tablename__ = "job_skills"

    job_id: Mapped[str] = mapped_column(
        "jobId", Text, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[str] = mapped_column(
        "skillId", Text, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )
