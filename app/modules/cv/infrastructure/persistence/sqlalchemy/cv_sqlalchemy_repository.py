from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, exists, select, update

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import CvModel, JobApplicationModel, JobModel
from app.common.database.models.application import ApplicationStatusColumn
from app.common.utils.time import utcnow

_TERMINAL_APPLICATION_STATUSES = (
    ApplicationStatusColumn.HIRED,
    ApplicationStatusColumn.REJECTED,
    ApplicationStatusColumn.WITHDRAWN,
)


class CvSqlAlchemyRepository:
    """Raw access to the cvs table (CvPrismaRepository in NestJS)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> CvModel | None:
        stmt = select(CvModel).where(CvModel.id == id, CvModel.deleted_at.is_(None))
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def find_all_by_user_id(self, user_id: str) -> list[CvModel]:
        stmt = (
            select(CvModel)
            .where(CvModel.user_id == user_id, CvModel.deleted_at.is_(None))
            .order_by(CvModel.updated_at.desc())
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def find_soft_deleted_before(self, cutoff: datetime) -> list[CvModel]:
        stmt = select(CvModel).where(CvModel.deleted_at.is_not(None), CvModel.deleted_at < cutoff)
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def create(self, data: dict[str, Any]) -> CvModel:
        async with self._db.transaction() as s:
            now = utcnow()
            cv = CvModel(created_at=now, updated_at=now, **data)
            s.add(cv)
            await s.flush()
            return cv

    async def update(self, id: str, data: dict[str, Any]) -> CvModel:
        async with self._db.transaction() as s:
            cv = await s.get(CvModel, id)
            if cv is None:
                raise RecordNotFoundError(f"CV {id} not found")
            for name, value in data.items():
                if name != "id":
                    setattr(cv, name, value)
            cv.updated_at = utcnow()
            await s.flush()
            return cv

    async def soft_delete(self, id: str) -> None:
        now = utcnow()
        async with self._db.transaction() as s:
            result = await s.execute(
                update(CvModel).where(CvModel.id == id).values(deleted_at=now, updated_at=now)
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"CV {id} not found")

    async def hard_delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(delete(CvModel).where(CvModel.id == id))
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"CV {id} not found")

    async def has_recruiter_access(self, cv_id: str, recruiter_id: str) -> bool:
        stmt = select(
            exists().where(
                JobApplicationModel.cv_id == cv_id,
                JobApplicationModel.job_id == JobModel.id,
                JobModel.posted_by_id == recruiter_id,
            )
        )
        async with self._db.session() as s:
            return bool((await s.execute(stmt)).scalar())

    async def has_active_application_reference(self, cv_id: str) -> bool:
        stmt = select(
            exists().where(
                JobApplicationModel.cv_id == cv_id,
                JobApplicationModel.status.not_in(_TERMINAL_APPLICATION_STATUSES),
            )
        )
        async with self._db.session() as s:
            return bool((await s.execute(stmt)).scalar())
