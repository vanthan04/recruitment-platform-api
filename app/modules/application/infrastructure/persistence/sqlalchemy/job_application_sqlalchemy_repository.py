from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import ApplicationStatusHistoryModel, JobApplicationModel
from app.common.utils.time import utcnow


class JobApplicationSqlAlchemyRepository:
    """Raw access to the job_applications table (JobApplicationPrismaRepository).

    No joins: candidate/CV summaries for the recruiter view are fetched through
    the lookup ports, never by reading another module's tables."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> JobApplicationModel | None:
        async with self._db.session() as s:
            return await s.get(JobApplicationModel, id)

    async def find_by_user_id_and_job_id(
        self, user_id: str, job_id: str
    ) -> JobApplicationModel | None:
        stmt = select(JobApplicationModel).where(
            JobApplicationModel.user_id == user_id, JobApplicationModel.job_id == job_id
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def find_by_ids(self, ids: list[str]) -> list[JobApplicationModel]:
        if not ids:
            return []
        stmt = select(JobApplicationModel).where(JobApplicationModel.id.in_(ids))
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def find_all_paginated(
        self, where: ColumnElement[bool], *, skip: int, take: int
    ) -> tuple[list[JobApplicationModel], int]:
        stmt = (
            select(JobApplicationModel)
            .where(where)
            .order_by(JobApplicationModel.created_at.desc())
            .offset(skip)
            .limit(take)
        )
        count = select(func.count()).select_from(JobApplicationModel).where(where)
        async with self._db.session() as s:
            applications = list((await s.scalars(stmt)).all())
            total = int((await s.execute(count)).scalar_one())
        return applications, total

    async def create(self, data: dict[str, Any]) -> JobApplicationModel:
        async with self._db.transaction() as s:
            now = utcnow()
            application = JobApplicationModel(
                id=str(uuid.uuid4()), created_at=now, updated_at=now, **data
            )
            s.add(application)
            await s.flush()
            return application

    async def update(self, id: str, data: dict[str, Any]) -> JobApplicationModel:
        async with self._db.transaction() as s:
            return await self._update(s, id, data)

    async def update_with_history(
        self, id: str, data: dict[str, Any], history: dict[str, Any]
    ) -> JobApplicationModel:
        """Status update + its audit-history row in one transaction: without it, a
        failure between the two writes leaves a status change nothing explains."""
        async with self._db.transaction() as s:
            application = await self._update(s, id, data)
            s.add(
                ApplicationStatusHistoryModel(id=str(uuid.uuid4()), created_at=utcnow(), **history)
            )
            await s.flush()
            return application

    async def count_by_job_id_grouped_by_status(self, job_id: str) -> list[tuple[str, int]]:
        stmt = (
            select(JobApplicationModel.status, func.count())
            .where(JobApplicationModel.job_id == job_id)
            .group_by(JobApplicationModel.status)
        )
        async with self._db.session() as s:
            return [(str(row[0]), int(row[1])) for row in (await s.execute(stmt)).all()]

    @staticmethod
    async def _update(s: AsyncSession, id: str, data: dict[str, Any]) -> JobApplicationModel:
        application = await s.get(JobApplicationModel, id)
        if application is None:
            raise RecordNotFoundError(f"Application {id} not found")
        for name, value in data.items():
            setattr(application, name, value)
        application.updated_at = utcnow()
        await s.flush()
        return application
