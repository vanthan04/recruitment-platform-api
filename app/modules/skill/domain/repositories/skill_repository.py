from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.skill.domain.entities.skill import Skill


class ISkillRepository(ABC):
    """Skill repository port. Exported for the job module's SkillLookupAdapter."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Skill | None: ...

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> list[Skill]: ...

    @abstractmethod
    async def exists_by_slug(self, slug: str) -> bool: ...

    @abstractmethod
    async def find_all(self) -> list[Skill]: ...

    @abstractmethod
    async def count_referencing_jobs(self, skill_id: str) -> int:
        """How many (non-deleted) jobs are tagged with this skill: job_skills
        cascades on delete, so deleting it would silently un-tag them."""

    @abstractmethod
    async def save(self, skill: Skill) -> Skill: ...

    @abstractmethod
    async def update(self, skill: Skill) -> Skill: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...
