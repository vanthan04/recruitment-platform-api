from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.interview.application.utils.interview_participant import (
    resolve_interview_participant,
)
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewMonitoringNotAllowedException,
    InterviewNotFoundException,
    InterviewRoomNotEnabledException,
    InterviewSessionNotOpenException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)


@dataclass(frozen=True, kw_only=True)
class MonitoringConsentResult:
    session_id: str
    consented_at: datetime
    notice_version: str


class RecordMonitoringConsentCommand(Command[MonitoringConsentResult]):
    def __init__(self, requester_id: str, interview_id: str, notice_version: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id
        self.notice_version = notice_version


@command_handler(RecordMonitoringConsentCommand)
class RecordMonitoringConsentHandler(
    ICommandHandler[RecordMonitoringConsentCommand, MonitoringConsentResult]
):
    """The candidate opts in to AI analysis of their own webcam for the current
    session. Only the candidate — never the recruiter — can do this, only for an
    interview held in the platform room, and only while a session is open. The
    consent (time + notice version) is persisted on the session before any frame
    is analysed. Re-starting under the same notice keeps the original consent; a
    different notice version is recorded as a new consent.

    Dispatched over the shared CommandBus by the monitoring gateway."""

    def __init__(
        self,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
    ) -> None:
        self._reads = read_repository
        self._sessions = session_repository

    async def execute(self, command: RecordMonitoringConsentCommand) -> MonitoringConsentResult:
        item = await self._reads.find_item_by_id(command.interview_id)
        if item is None:
            raise InterviewNotFoundException(command.interview_id)

        if resolve_interview_participant(item, command.requester_id) != "CANDIDATE":
            raise InterviewMonitoringNotAllowedException()
        if not item.interview.use_room:
            raise InterviewRoomNotEnabledException()

        session = await self._sessions.find_open_by_interview_id(command.interview_id)
        if session is None:
            raise InterviewSessionNotOpenException()

        if session.monitoring_notice_version != command.notice_version:
            session.record_monitoring_consent(command.notice_version)
            await self._sessions.update(session)

        return MonitoringConsentResult(
            session_id=session.id,
            consented_at=session.monitoring_consent_at,  # type: ignore[arg-type]
            notice_version=session.monitoring_notice_version,  # type: ignore[arg-type]
        )
