from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from app.common.database.errors import is_unique_violation, unique_constraint_name
from app.common.database.models.interview import INTERVIEW_SESSIONS_OPEN_UNIQUE
from app.common.events.event_bus import EventBus
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewSessionAlreadyOpenException,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)
from app.modules.interview.infrastructure.events.interview_room_closed_event import (
    INTERVIEW_ROOM_CLOSED_EVENT,
    InterviewRoomClosedEvent,
)
from app.modules.interview.infrastructure.persistence.mappers.interview_mappers import (
    InterviewSessionMapper,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_session_sqlalchemy_repository import (  # noqa: E501
    InterviewSessionSqlAlchemyRepository,
)


class InterviewSessionInfraRepository(IInterviewSessionRepository):
    def __init__(
        self, session_sqlalchemy: InterviewSessionSqlAlchemyRepository, event_bus: EventBus
    ) -> None:
        self._sessions = session_sqlalchemy
        self._events = event_bus

    async def find_by_id(self, id: str) -> InterviewSession | None:
        raw = await self._sessions.find_by_id(id)
        return InterviewSessionMapper.to_domain(raw) if raw else None

    async def find_by_interview_id(self, interview_id: str) -> list[InterviewSession]:
        raws = await self._sessions.find_by_interview_id(interview_id)
        return [InterviewSessionMapper.to_domain(r) for r in raws]

    async def find_open_by_interview_id(self, interview_id: str) -> InterviewSession | None:
        raw = await self._sessions.find_open_by_interview_id(interview_id)
        return InterviewSessionMapper.to_domain(raw) if raw else None

    async def save(self, session: InterviewSession) -> InterviewSession:
        try:
            raw = await self._sessions.create(InterviewSessionMapper.to_persistence(session))
        except IntegrityError as error:
            # A concurrent start passed the handler's pre-check; the partial
            # unique index is the real guard. Only that index is translated: any
            # other unique violation is a genuine bug and must surface as such.
            if (
                is_unique_violation(error)
                and unique_constraint_name(error) == INTERVIEW_SESSIONS_OPEN_UNIQUE
            ):
                raise InterviewSessionAlreadyOpenException() from None
            raise
        return InterviewSessionMapper.to_domain(raw)

    async def update(self, session: InterviewSession) -> InterviewSession:
        raw = await self._sessions.update(
            session.id,
            {
                "ended_at": session.ended_at,
                "monitoring_consent_at": session.monitoring_consent_at,
                "monitoring_notice_version": session.monitoring_notice_version,
            },
        )
        if not session.is_open():
            self._events.emit(
                INTERVIEW_ROOM_CLOSED_EVENT, InterviewRoomClosedEvent(session.interview_id)
            )
        return InterviewSessionMapper.to_domain(raw)
