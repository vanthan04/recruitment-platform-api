from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class InterviewJobLookupResult:
    id: str
    title: str
    posted_by_id: str


class IInterviewJobLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, job_id: str) -> InterviewJobLookupResult | None: ...
