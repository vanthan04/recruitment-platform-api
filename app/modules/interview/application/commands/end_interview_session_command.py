from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewSessionResponseDto,
)
from app.modules.interview.application.mappers.interview_response_mapper import (
    InterviewDetailResponseMapper,
)
from app.modules.interview.application.utils.interview_participant import (
    resolve_interview_participant,
)
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewNotFoundException,
    InterviewSessionNotFoundException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)


class EndInterviewSessionCommand(Command[InterviewSessionResponseDto]):
    def __init__(self, requester_id: str, interview_id: str, session_id: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id
        self.session_id = session_id


@command_handler(EndInterviewSessionCommand)
class EndInterviewSessionHandler(
    ICommandHandler[EndInterviewSessionCommand, InterviewSessionResponseDto]
):
    """Ends a session. Either participant may end it (the recruiter can close one
    the candidate left open). Deliberately allowed even when the interview or
    application has since reached a final status, so a stale session can always
    be closed."""

    def __init__(
        self,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
    ) -> None:
        self._reads = read_repository
        self._sessions = session_repository

    async def execute(self, command: EndInterviewSessionCommand) -> InterviewSessionResponseDto:
        item = await self._reads.find_item_by_id(command.interview_id)
        if item is None:
            raise InterviewNotFoundException(command.interview_id)
        resolve_interview_participant(item, command.requester_id)

        session = await self._sessions.find_by_id(command.session_id)
        # A session id from a different interview is "not found", not
        # "forbidden": it must not reveal that the id exists.
        if session is None or session.interview_id != command.interview_id:
            raise InterviewSessionNotFoundException(command.session_id)

        session.end()
        saved = await self._sessions.update(session)
        return InterviewDetailResponseMapper.session_to_dto(saved)
