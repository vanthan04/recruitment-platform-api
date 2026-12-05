from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import JobModel, JobSkillModel
from app.common.database.models.job import JobStatusColumn
from app.common.utils.time import utcnow


@dataclass(frozen=True)
class JobSkillLink:
    job_id: str
    skill_id: str


class JobSqlAlchemyRepository:
    """Raw access to the jobs/job_skills tables (JobPrismaRepository in NestJS).

    No joins into company/category/skill tables: their summaries are attached
    in JobInfraRepository through the lookup ports."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> JobModel | None:
        stmt = select(JobModel).where(JobModel.id == id, JobModel.deleted_at.is_(None))
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def find_by_ids(self, ids: list[str]) -> list[JobModel]:
        if not ids:
            return []
        stmt = select(JobModel).where(JobModel.id.in_(ids), JobModel.deleted_at.is_(None))
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def find_all_paginated(
        self,
        *,
        skip: int,
        take: int,
        where: list[ColumnElement[bool]],
        order_by: list[Any] | None = None,
    ) -> tuple[list[JobModel], int]:
        stmt = (
            select(JobModel)
            .where(*where)
            .order_by(*(order_by or [JobModel.created_at.desc()]))
            .offset(skip)
            .limit(take)
        )
        count = select(func.count()).select_from(JobModel).where(*where)
        async with self._db.session() as s:
            jobs = list((await s.scalars(stmt)).all())
            total = int((await s.execute(count)).scalar_one())
        return jobs, total

    async def find_expired_open(self) -> list[JobModel]:
        stmt = select(JobModel).where(
            JobModel.status == JobStatusColumn.OPEN,
            JobModel.deleted_at.is_(None),
            JobModel.expires_at < utcnow(),
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def create(self, data: dict[str, Any], skill_ids: list[str] | None = None) -> JobModel:
        # Job row + its skill tags land in one transaction: a failure between the
        # two writes must not leave a job whose skills differ from the request.
        async with self._db.transaction() as s:
            now = utcnow()
            job = JobModel(
                id=str(uuid.uuid4()), view_count=0, created_at=now, updated_at=now, **data
            )
            s.add(job)
            await s.flush()
            if skill_ids:
                await self._insert_skills(s, job.id, skill_ids)
            return job

    async def update(
        self, id: str, data: dict[str, Any], skill_ids: list[str] | None = None
    ) -> JobModel:
        async with self._db.transaction() as s:
            job = await s.get(JobModel, id)
            if job is None:
                raise RecordNotFoundError(f"Job {id} not found")
            for name, value in data.items():
                setattr(job, name, value)
            job.updated_at = utcnow()
            await s.flush()
            if skill_ids is not None:
                await s.execute(delete(JobSkillModel).where(JobSkillModel.job_id == id))
                if skill_ids:
                    await self._insert_skills(s, id, skill_ids)
            return job

    async def delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(delete(JobModel).where(JobModel.id == id))
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Job {id} not found")

    async def increment_view_count(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(
                update(JobModel)
                .where(JobModel.id == id)
                .values(view_count=JobModel.view_count + 1, updated_at=utcnow())
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Job {id} not found")

    async def find_skill_ids_by_job_ids(self, job_ids: list[str]) -> list[JobSkillLink]:
        """The job_skills join rows for a batch of jobs: just the ids."""
        if not job_ids:
            return []
        stmt = select(JobSkillModel.job_id, JobSkillModel.skill_id).where(
            JobSkillModel.job_id.in_(job_ids)
        )
        async with self._db.session() as s:
            return [JobSkillLink(job_id=r[0], skill_id=r[1]) for r in (await s.execute(stmt)).all()]

    @staticmethod
    async def _insert_skills(s: AsyncSession, job_id: str, skill_ids: list[str]) -> None:
        unique_ids = list(dict.fromkeys(skill_ids))
        await s.execute(
            insert(JobSkillModel), [{"job_id": job_id, "skill_id": sid} for sid in unique_ids]
        )
