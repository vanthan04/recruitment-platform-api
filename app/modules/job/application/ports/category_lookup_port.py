from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class JobCategorySummary:
    id: str
    name: str
    slug: str


class ICategoryLookupPort(ABC):
    """What the job module needs from the category module: an existence check
    (write validation) and batch summaries (read enrichment)."""

    @abstractmethod
    async def exists(self, category_id: str) -> bool: ...

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobCategorySummary]: ...
