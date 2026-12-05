"""Single SQLAlchemy implementation of ISkillRepository.

A name + slug lookup table has no second persistence implementation to justify
the infra-repository / sqlalchemy-repository / mapper split the bigger modules
use, so this one class does all three (as CategoryPrismaRepository did)."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import JobModel, JobSkillModel, SkillModel
from app.common.utils.time import utcnow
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

    async def exists_by_slug(self, slug: str) -> bool:
        async with self._db.session() as s:
            found = await s.scalar(select(SkillModel.id).where(SkillModel.slug == slug))
        return found is not None

    async def find_all(self) -> list[Skill]:
        async with self._db.session() as s:
            rows = (await s.scalars(select(SkillModel).order_by(SkillModel.name.asc()))).all()
            return [_to_domain(r) for r in rows]

    async def count_referencing_jobs(self, skill_id: str) -> int:
        # Reads the job tables directly instead of a port into the job module:
        # job already depends on skill, a port the other way would be a cycle.
        stmt = (
            select(func.count())
            .select_from(JobSkillModel)
            .join(JobModel, JobModel.id == JobSkillModel.job_id)
            .where(JobSkillModel.skill_id == skill_id, JobModel.deleted_at.is_(None))
        )
        async with self._db.session() as s:
            return int((await s.execute(stmt)).scalar_one())

    async def save(self, skill: Skill) -> Skill:
        async with self._db.transaction() as s:
            now = utcnow()
            row = SkillModel(
                id=str(uuid.uuid4()),
                name=skill.name,
                slug=skill.slug,
                created_at=now,
                updated_at=now,
            )
            s.add(row)
            await s.flush()
            return _to_domain(row)

    async def update(self, skill: Skill) -> Skill:
        async with self._db.transaction() as s:
            row = await s.get(SkillModel, skill.id)
            if row is None:
                raise RecordNotFoundError(f"Skill {skill.id} not found")
            row.name = skill.name
            row.slug = skill.slug
            row.updated_at = utcnow()
            await s.flush()
            return _to_domain(row)

    async def delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(delete(SkillModel).where(SkillModel.id == id))
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Skill {id} not found")
