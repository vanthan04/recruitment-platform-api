from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class JobSkillSummary:
    id: str
    name: str
    slug: str


class ISkillLookupPort(ABC):
    """What the job module needs from the skill module: batch existence/summaries."""

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobSkillSummary]: ...
