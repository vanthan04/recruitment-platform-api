from __future__ import annotations

from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort, JobSkillSummary
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


class SkillLookupAdapter(ISkillLookupPort):
    def __init__(self, skill_repository: ISkillRepository) -> None:
        self._skills = skill_repository

    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobSkillSummary]:
        skills = await self._skills.find_many_by_ids(list(dict.fromkeys(ids)))
        return {s.id: JobSkillSummary(id=s.id, name=s.name, slug=s.slug) for s in skills}
