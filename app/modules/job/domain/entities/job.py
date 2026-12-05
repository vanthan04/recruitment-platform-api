from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.domain.unset import UNSET
from app.common.utils.time import utcnow
from app.modules.job.domain.exceptions.job_exceptions import (
    JobAlreadyClosedException,
    JobAlreadyDeletedException,
    JobAlreadyOpenException,
    JobNotClosedException,
    JobOwnershipException,
)
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_level import JobLevel
from app.modules.job.domain.value_objects.job_status import JobStatus
from app.modules.job.domain.value_objects.salary_range import SalaryRange
from app.modules.job.domain.value_objects.work_mode import WorkMode


@dataclass(frozen=True)
class CompanySummary:
    """Read-only snapshot of the owning company, attached by the infrastructure
    layer. Not part of Job's own persistence."""

    id: str
    name: str
    logo_url: str | None


@dataclass(frozen=True)
class CategorySummary:
    id: str
    name: str
    slug: str


@dataclass(frozen=True)
class SkillSummary:
    id: str
    name: str
    slug: str


@dataclass(kw_only=True)
class JobDetailsUpdate:
    """``Job.update_details`` input: ``UNSET`` leaves a field as it is."""

    title: str | None = UNSET
    description: str | None = UNSET
    location: str | None = UNSET
    address: str | None = UNSET
    employment_type: EmploymentType | None = UNSET
    work_mode: WorkMode | None = UNSET
    level: JobLevel | None = UNSET
    category_id: str | None = UNSET
    requirements: list[str] | None = UNSET
    benefits: list[str] | None = UNSET
    working_hours: list[str] | None = UNSET
    salary_min: int | None = UNSET
    salary_max: int | None = UNSET
    currency: str | None = UNSET
    expires_at: datetime | None = UNSET


@dataclass(kw_only=True)
class Job(BaseEntity):
    """Job aggregate root: all job business rules live here. Framework-agnostic."""

    title: str
    description: str
    company_id: str
    location: str
    posted_by_id: str
    company: CompanySummary | None = None
    category_id: str | None = None
    category: CategorySummary | None = None
    address: str | None = None
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    work_mode: WorkMode = WorkMode.ONSITE
    level: JobLevel | None = None
    status: JobStatus = JobStatus.DRAFT
    view_count: int = 0
    salary: SalaryRange = field(default_factory=lambda: SalaryRange(None, None))
    requirements: list[str] = field(default_factory=list)
    benefits: list[str] = field(default_factory=list)
    working_hours: list[str] = field(default_factory=list)
    expires_at: datetime | None = None
    deleted_at: datetime | None = None
    skills: list[SkillSummary] = field(default_factory=list)

    # ─── Business logic ──────────────────────────────────

    def open(self) -> None:
        if self.status == JobStatus.OPEN:
            raise JobAlreadyOpenException()
        self.status = JobStatus.OPEN

    def close(self) -> None:
        if self.status == JobStatus.CLOSED:
            raise JobAlreadyClosedException()
        self.status = JobStatus.CLOSED

    def reopen(self) -> None:
        if self.status != JobStatus.CLOSED:
            raise JobNotClosedException()
        self.status = JobStatus.OPEN

    def soft_delete(self) -> None:
        if self.deleted_at:
            raise JobAlreadyDeletedException()
        self.deleted_at = utcnow()
        self.status = JobStatus.CLOSED

    def ensure_owner(self, user_id: str) -> None:
        if self.posted_by_id != user_id:
            raise JobOwnershipException()

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at < utcnow()

    @property
    def is_open(self) -> bool:
        return self.status == JobStatus.OPEN and not self.is_expired and not self.deleted_at

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def belongs_to(self, user_id: str) -> bool:
        return self.posted_by_id == user_id

    def update_details(self, data: JobDetailsUpdate) -> None:
        # Truthiness for required fields (an empty/null value never blanks them),
        # "was it sent" for nullable ones, exactly as in the NestJS entity.
        if data.title:
            self.title = data.title
        if data.description:
            self.description = data.description
        if data.location:
            self.location = data.location
        if data.address is not UNSET:
            self.address = data.address
        if data.employment_type:
            self.employment_type = data.employment_type
        if data.work_mode:
            self.work_mode = data.work_mode
        if data.level is not UNSET:
            self.level = data.level
        if data.category_id is not UNSET:
            self.category_id = data.category_id
        if data.requirements is not UNSET:
            self.requirements = data.requirements or []
        if data.benefits is not UNSET:
            self.benefits = data.benefits or []
        if data.working_hours is not UNSET:
            self.working_hours = data.working_hours or []
        if data.expires_at is not UNSET and data.expires_at is not None:
            self.expires_at = data.expires_at

        if any(v is not UNSET for v in (data.salary_min, data.salary_max, data.currency)):
            # `??` semantics: a null keeps the current value.
            self.salary = SalaryRange(
                _coalesce(data.salary_min, self.salary.min),
                _coalesce(data.salary_max, self.salary.max),
                _coalesce(data.currency, self.salary.currency) or "VND",
            )


def _coalesce(value, fallback):  # type: ignore[no-untyped-def]
    return fallback if value is UNSET or value is None else value
