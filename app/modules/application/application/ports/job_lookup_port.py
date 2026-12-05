from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class JobLookupResult:
    id: str
    title: str
    posted_by_id: str
    is_open: bool
    is_expired: bool
    is_deleted: bool
    view_count: int


class IJobLookupPort(ABC):
    """What the application module needs from the job module."""

    @abstractmethod
    async def find_by_id(self, job_id: str) -> JobLookupResult | None: ...
