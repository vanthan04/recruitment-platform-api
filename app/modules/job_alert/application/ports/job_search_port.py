from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, kw_only=True)
class JobDigestItem:
    title: str
    location: str
    company_name: str | None


@dataclass(frozen=True, kw_only=True)
class JobSearchFilters:
    keyword: str | None = None
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    category_id: str | None = None


@dataclass(frozen=True)
class JobDigestResult:
    items: list[JobDigestItem] = field(default_factory=list)
    """Capped at the adapter's display limit \u2014 see ``total`` for the real match count."""
    total: int = 0


class IJobAlertJobSearchPort(ABC):
    @abstractmethod
    async def find_recent_matching_jobs(
        self, filters: JobSearchFilters, since: datetime
    ) -> JobDigestResult: ...
