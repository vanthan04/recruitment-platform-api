from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ChatJobLookupResult:
    id: str
    title: str
    posted_by_id: str
    company_id: str


class IChatJobLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, job_id: str) -> ChatJobLookupResult | None: ...

    @abstractmethod
    async def find_many_by_ids(self, job_ids: list[str]) -> dict[str, ChatJobLookupResult]: ...
