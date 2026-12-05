from __future__ import annotations

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.models import SkillModel
from app.modules.skill.domain.entities.skill import Skill
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


def _to_domain(raw: SkillModel) -> Skill:
    return Skill(
        id=raw.id,
        name=raw.name,
        slug=raw.slug,
        created_at=raw.created_at,
        updated_at=raw.updated_at,
    )


class SkillSqlAlchemyRepository(ISkillRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> Skill | None:
        async with self._db.session() as s:
            raw = await s.get(SkillModel, id)
            return _to_domain(raw) if raw else None

    async def find_many_by_ids(self, ids: list[str]) -> list[Skill]:
        if not ids:
            return []
        async with self._db.session() as s:
            rows = (await s.scalars(select(SkillModel).where(SkillModel.id.in_(ids)))).all()
            return [_to_domain(r) for r in rows]
