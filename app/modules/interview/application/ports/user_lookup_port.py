from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class InterviewUserLookupResult:
    id: str
    email: str
    full_name: str


class IInterviewUserLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, user_id: str) -> InterviewUserLookupResult | None: ...
