from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.value_objects.job_sort_option import JobSortOption


@dataclass(kw_only=True)
class JobSearchParams:
    page: int
    limit: int
    keyword: str | None = None
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    company_id: str | None = None
    category_id: str | None = None
    level: str | None = None
    sort: JobSortOption | None = None
    skill_ids: list[str] | None = None
    created_after: datetime | None = None


@dataclass(kw_only=True)
class RecruiterJobSearchParams:
    recruiter_id: str
    page: int
    limit: int
    status: str | None = None


@dataclass
class PaginatedJobs:
    jobs: list[Job] = field(default_factory=list)
    total: int = 0


class IJobRepository(ABC):
    """Job repository port; the implementation lives in infrastructure."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Job | None: ...

    @abstractmethod
    async def find_by_ids(self, ids: list[str]) -> list[Job]: ...

    @abstractmethod
    async def find_all_paginated(self, params: JobSearchParams) -> PaginatedJobs: ...

    @abstractmethod
    async def find_all_by_recruiter_paginated(
        self, params: RecruiterJobSearchParams
    ) -> PaginatedJobs: ...

    @abstractmethod
    async def find_expired_open_jobs(self) -> list[Job]: ...

    @abstractmethod
    async def increment_view_count(self, id: str) -> None: ...

    @abstractmethod
    async def save(self, job: Job, skill_ids: list[str] | None = None) -> Job:
        """``skill_ids``, when given, sets the job's skill tags in the same
        transaction as the job write; ``None`` leaves skills untouched."""

    @abstractmethod
    async def update(self, job: Job, skill_ids: list[str] | None = None) -> Job: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...
