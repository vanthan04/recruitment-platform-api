from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import InterviewScheduleModel, InterviewSessionModel
from app.common.utils.time import utcnow
from app.modules.interview.domain.value_objects.interview_status import ACTIONABLE_STATUSES

# The "still pending" statuses — mirrors InterviewSchedule.is_active().
_ACTIVE = [s.value for s in ACTIONABLE_STATUSES]


class InterviewScheduleSqlAlchemyRepository:
    """Raw access to interview_schedules (InterviewSchedulePrismaRepository)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> InterviewScheduleModel | None:
        async with self._db.session() as s:
            return await s.get(InterviewScheduleModel, id)

    async def find_by_application_id(self, job_application_id: str) -> list[InterviewScheduleModel]:
        stmt = (
            select(InterviewScheduleModel)
            .where(InterviewScheduleModel.job_application_id == job_application_id)
            .order_by(InterviewScheduleModel.scheduled_at.desc())
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def create(self, data: dict[str, Any]) -> InterviewScheduleModel:
        async with self._db.transaction() as s:
            now = utcnow()
            row = InterviewScheduleModel(
                id=str(uuid.uuid4()), created_at=now, updated_at=now, **data
            )
            s.add(row)
            await s.flush()
            return row

    async def update(self, id: str, data: dict[str, Any]) -> InterviewScheduleModel:
        async with self._db.transaction() as s:
            row = await s.get(InterviewScheduleModel, id)
            if row is None:
                raise RecordNotFoundError(f"Interview {id} not found")
            for key, value in data.items():
                setattr(row, key, value)
            row.updated_at = utcnow()
            if data.get("status") not in _ACTIVE:
                # Completed / cancelled / no-show: an interview that is over
                # cannot have a session still in progress. Same transaction, so
                # the two can never be observed out of step.
                await s.execute(
                    update(InterviewSessionModel)
                    .where(
                        InterviewSessionModel.interview_id == id,
                        InterviewSessionModel.ended_at.is_(None),
                    )
                    .values(ended_at=utcnow())
                )
            await s.flush()
            return row

    async def find_unreminded_starting_between(
        self, start: datetime, end: datetime, limit: int
    ) -> list[InterviewScheduleModel]:
        stmt = (
            select(InterviewScheduleModel)
            .where(
                InterviewScheduleModel.status.in_(_ACTIVE),
                InterviewScheduleModel.reminder_sent_at.is_(None),
                InterviewScheduleModel.scheduled_at > start,
                InterviewScheduleModel.scheduled_at <= end,
            )
            .order_by(InterviewScheduleModel.scheduled_at.asc())
            .limit(limit)
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def claim_reminder(self, id: str, scheduled_at: datetime, at: datetime) -> int:
        """How many rows changed: 1 if this caller claimed it, 0 if it lost the
        race (or the row changed)."""
        async with self._db.transaction() as s:
            result = await s.execute(
                update(InterviewScheduleModel)
                .where(
                    InterviewScheduleModel.id == id,
                    InterviewScheduleModel.scheduled_at == scheduled_at,
                    InterviewScheduleModel.reminder_sent_at.is_(None),
                    InterviewScheduleModel.status.in_(_ACTIVE),
                )
                # Prisma's updateMany also bumps @updatedAt.
                .values(reminder_sent_at=at, updated_at=utcnow())
            )
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
