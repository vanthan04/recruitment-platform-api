from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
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
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)


class ListInterviewSessionsQuery(Query[list[InterviewSessionResponseDto]]):
    def __init__(self, requester_id: str, interview_id: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id


@query_handler(ListInterviewSessionsQuery)
class ListInterviewSessionsHandler(
    IQueryHandler[ListInterviewSessionsQuery, list[InterviewSessionResponseDto]]
):
    def __init__(
        self,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
    ) -> None:
        self._reads = read_repository
        self._sessions = session_repository

    async def execute(self, query: ListInterviewSessionsQuery) -> list[InterviewSessionResponseDto]:
        item = await self._reads.find_item_by_id(query.interview_id)
        if item is None:
            raise InterviewNotFoundException(query.interview_id)
        resolve_interview_participant(item, query.requester_id)

        sessions = await self._sessions.find_by_interview_id(query.interview_id)
        return [InterviewDetailResponseMapper.session_to_dto(s) for s in sessions]
