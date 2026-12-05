from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, and_, exists, func, or_, select

from app.common.database.database import Database
from app.common.database.models import (
    InterviewScheduleModel,
    InterviewSessionModel,
    JobApplicationModel,
    JobModel,
    ProfileModel,
)
from app.common.utils.time import utcnow
from app.modules.interview.domain.value_objects.interview_status import (
    ACTIONABLE_STATUSES,
    InterviewStatus,
)

# Mirrors InterviewSchedule.is_active().
_ACTIVE = [s.value for s in ACTIONABLE_STATUSES]


@dataclass(frozen=True)
class InterviewItemRow:
    """An interview row plus the related columns the read side needs."""

    schedule: InterviewScheduleModel
    candidate_id: str
    application_status: str
    job_id: str
    job_title: str
    recruiter_id: str
    candidate_name: str | None
    open_session_id: str | None


def _open_session_id() -> Any:
    # The open session, if any (at most one — partial unique index).
    return (
        select(InterviewSessionModel.id)
        .where(
            InterviewSessionModel.interview_id == InterviewScheduleModel.id,
            InterviewSessionModel.ended_at.is_(None),
        )
        .limit(1)
        .scalar_subquery()
    )


def _joined(stmt: Select[Any]) -> Select[Any]:
    return stmt.join(
        JobApplicationModel, JobApplicationModel.id == InterviewScheduleModel.job_application_id
    ).join(JobModel, JobModel.id == JobApplicationModel.job_id)


def _item_select() -> Select[Any]:
    stmt = select(
        InterviewScheduleModel,
        JobApplicationModel.user_id,
        JobApplicationModel.status,
        JobApplicationModel.job_id,
        JobModel.title,
        JobModel.posted_by_id,
        ProfileModel.full_name,
        _open_session_id().label("open_session_id"),
    )
    return _joined(stmt).outerjoin(
        ProfileModel, ProfileModel.user_id == JobApplicationModel.user_id
    )


def _to_row(row: Any) -> InterviewItemRow:
    schedule, user_id, status, job_id, title, posted_by_id, full_name, open_id = row
    return InterviewItemRow(
        schedule=schedule,
        candidate_id=user_id,
        application_status=status.value if hasattr(status, "value") else str(status),
        job_id=job_id,
        job_title=title,
        recruiter_id=posted_by_id,
        candidate_name=full_name,
        open_session_id=open_id,
    )


class InterviewReadSqlAlchemyRepository:
    """Participant-scoped interview reads joined with application, job and the
    candidate's profile (InterviewReadPrismaRepository)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_item_by_id(self, id: str) -> InterviewItemRow | None:
        stmt = _item_select().where(InterviewScheduleModel.id == id)
        async with self._db.session() as s:
            row = (await s.execute(stmt)).first()
        return _to_row(row) if row else None

    async def find_for_participant(
        self,
        *,
        user_id: str,
        status: InterviewStatus | None,
        upcoming: bool | None,
        in_progress: bool | None,
        skip: int,
        take: int,
    ) -> tuple[list[InterviewItemRow], int]:
        conditions: list[Any] = [
            or_(JobApplicationModel.user_id == user_id, JobModel.posted_by_id == user_id)
        ]
        if status:
            conditions.append(InterviewScheduleModel.status == status.value)
        if upcoming:
            conditions.append(InterviewScheduleModel.status.in_(_ACTIVE))
            conditions.append(InterviewScheduleModel.scheduled_at >= utcnow())
        if in_progress:
            conditions.append(
                exists().where(
                    InterviewSessionModel.interview_id == InterviewScheduleModel.id,
                    InterviewSessionModel.ended_at.is_(None),
                )
            )
        where = and_(*conditions)

        if upcoming:
            order = [InterviewScheduleModel.scheduled_at.asc(), InterviewScheduleModel.id.asc()]
        else:
            order = [InterviewScheduleModel.scheduled_at.desc(), InterviewScheduleModel.id.desc()]

        items_stmt = _item_select().where(where).order_by(*order).offset(skip).limit(take)
        count_stmt = _joined(select(func.count()).select_from(InterviewScheduleModel)).where(where)
        async with self._db.session() as s:
            rows = (await s.execute(items_stmt)).all()
            total = await s.scalar(count_stmt)
        return [_to_row(r) for r in rows], total or 0
