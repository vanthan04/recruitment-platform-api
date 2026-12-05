from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class InterviewApplicationLookupResult:
    id: str
    user_id: str
    job_id: str
    status: str


class IInterviewApplicationLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, application_id: str) -> InterviewApplicationLookupResult | None: ...
