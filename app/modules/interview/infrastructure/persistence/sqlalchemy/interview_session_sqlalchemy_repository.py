from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import InterviewSessionModel
from app.common.utils.time import utcnow


class InterviewSessionSqlAlchemyRepository:
    """Raw access to interview_sessions (InterviewSessionPrismaRepository)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> InterviewSessionModel | None:
        async with self._db.session() as s:
            return await s.get(InterviewSessionModel, id)

    async def find_by_interview_id(self, interview_id: str) -> list[InterviewSessionModel]:
        stmt = (
            select(InterviewSessionModel)
            .where(InterviewSessionModel.interview_id == interview_id)
            .order_by(InterviewSessionModel.started_at.desc(), InterviewSessionModel.id.desc())
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def find_open_by_interview_id(self, interview_id: str) -> InterviewSessionModel | None:
        stmt = select(InterviewSessionModel).where(
            InterviewSessionModel.interview_id == interview_id,
            InterviewSessionModel.ended_at.is_(None),
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def create(self, data: dict[str, Any]) -> InterviewSessionModel:
        async with self._db.transaction() as s:
            row = InterviewSessionModel(created_at=utcnow(), **data)
            s.add(row)
            await s.flush()
            return row

    async def update(self, id: str, data: dict[str, Any]) -> InterviewSessionModel:
        async with self._db.transaction() as s:
            row = await s.get(InterviewSessionModel, id)
            if row is None:
                raise RecordNotFoundError(f"Interview session {id} not found")
            for key, value in data.items():
                setattr(row, key, value)
            await s.flush()
            return row
