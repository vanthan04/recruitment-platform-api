from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewSessionResponseDto,
)
from app.modules.interview.application.mappers.interview_response_mapper import (
    InterviewDetailResponseMapper,
)
from app.modules.interview.application.utils.ensure_application_interviewable import (
    ensure_application_interviewable,
)
from app.modules.interview.application.utils.interview_participant import (
    resolve_interview_participant,
)
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewNotActionableException,
    InterviewNotFoundException,
    InterviewSessionAlreadyOpenException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)


class StartInterviewSessionCommand(Command[InterviewSessionResponseDto]):
    def __init__(self, requester_id: str, interview_id: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id


@command_handler(StartInterviewSessionCommand)
class StartInterviewSessionHandler(
    ICommandHandler[StartInterviewSessionCommand, InterviewSessionResponseDto]
):
    """Starts a session for an interview. Allowed for the candidate and the
    job-owning recruiter, only while the interview is still pending
    (SCHEDULED/RESCHEDULED), its application is not in a final status, and no
    other session is already open."""

    def __init__(
        self,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
    ) -> None:
        self._reads = read_repository
        self._sessions = session_repository

    async def execute(self, command: StartInterviewSessionCommand) -> InterviewSessionResponseDto:
        item = await self._reads.find_item_by_id(command.interview_id)
        if item is None:
            raise InterviewNotFoundException(command.interview_id)

        resolve_interview_participant(item, command.requester_id)
        ensure_application_interviewable(item.application_status)
        if not item.interview.is_active():
            raise InterviewNotActionableException("started")

        if await self._sessions.find_open_by_interview_id(command.interview_id):
            raise InterviewSessionAlreadyOpenException()

        # A concurrent start that slips past the check above is rejected by the
        # DB's partial unique index and surfaces from save() as the same
        # InterviewSessionAlreadyOpenException.
        saved = await self._sessions.save(
            InterviewSession(interview_id=command.interview_id, started_by_id=command.requester_id)
        )
        return InterviewDetailResponseMapper.session_to_dto(saved)
