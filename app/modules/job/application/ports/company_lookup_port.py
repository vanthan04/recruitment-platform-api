from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class JobCompanySummary:
    id: str
    name: str
    logo_url: str | None


class ICompanyLookupPort(ABC):
    """What the job module needs from the company module: batch summaries, and a
    keyword -> ids lookup so job search can match company names without
    querying the company table directly."""

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobCompanySummary]: ...

    @abstractmethod
    async def search_ids_by_keyword(self, keyword: str) -> list[str]: ...
