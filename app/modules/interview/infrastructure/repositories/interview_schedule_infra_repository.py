from __future__ import annotations

from datetime import datetime

from app.common.events.event_bus import EventBus
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)
from app.modules.interview.infrastructure.events.interview_room_closed_event import (
    INTERVIEW_ROOM_CLOSED_EVENT,
    InterviewRoomClosedEvent,
)
from app.modules.interview.infrastructure.persistence.mappers.interview_mappers import (
    InterviewScheduleMapper,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_schedule_sqlalchemy_repository import (  # noqa: E501
    InterviewScheduleSqlAlchemyRepository,
)


class InterviewScheduleInfraRepository(IInterviewScheduleRepository):
    def __init__(
        self, schedule_sqlalchemy: InterviewScheduleSqlAlchemyRepository, event_bus: EventBus
    ) -> None:
        self._schedules = schedule_sqlalchemy
        self._events = event_bus

    async def find_by_id(self, id: str) -> InterviewSchedule | None:
        raw = await self._schedules.find_by_id(id)
        return InterviewScheduleMapper.to_domain(raw) if raw else None

    async def find_by_application_id(self, job_application_id: str) -> list[InterviewSchedule]:
        raws = await self._schedules.find_by_application_id(job_application_id)
        return [InterviewScheduleMapper.to_domain(r) for r in raws]

    async def save(self, interview: InterviewSchedule) -> InterviewSchedule:
        raw = await self._schedules.create(InterviewScheduleMapper.to_persistence(interview))
        return InterviewScheduleMapper.to_domain(raw)

    async def find_unreminded_starting_between(
        self, start: datetime, end: datetime, limit: int
    ) -> list[InterviewSchedule]:
        raws = await self._schedules.find_unreminded_starting_between(start, end, limit)
        return [InterviewScheduleMapper.to_domain(r) for r in raws]

    async def claim_reminder(self, id: str, scheduled_at: datetime, at: datetime) -> bool:
        return await self._schedules.claim_reminder(id, scheduled_at, at) == 1

    async def update(self, interview: InterviewSchedule) -> InterviewSchedule:
        raw = await self._schedules.update(
            interview.id, InterviewScheduleMapper.to_persistence(interview)
        )
        # A finished/cancelled interview had its open session closed in the same
        # transaction (see InterviewScheduleSqlAlchemyRepository.update) — tell the room.
        if not interview.is_active():
            self._events.emit(INTERVIEW_ROOM_CLOSED_EVENT, InterviewRoomClosedEvent(interview.id))
        return InterviewScheduleMapper.to_domain(raw)
