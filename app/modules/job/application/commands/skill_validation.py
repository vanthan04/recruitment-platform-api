from __future__ import annotations

from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.domain.exceptions.job_exceptions import JobSkillNotFoundException


def dedupe(ids: list[str]) -> list[str]:
    """``[...new Set(ids)]``: order-preserving de-duplication."""
    return list(dict.fromkeys(ids))


async def ensure_skills_exist(skill_lookup: ISkillLookupPort, skill_ids: list[str]) -> None:
    if not skill_ids:
        return
    found = await skill_lookup.find_many_by_ids(skill_ids)
    missing = [id for id in skill_ids if id not in found]
    if missing:
        raise JobSkillNotFoundException(", ".join(missing))
