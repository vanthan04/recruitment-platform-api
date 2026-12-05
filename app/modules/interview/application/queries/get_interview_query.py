from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewDetailResponseDto,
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


class GetInterviewQuery(Query[InterviewDetailResponseDto]):
    def __init__(self, requester_id: str, interview_id: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id


@query_handler(GetInterviewQuery)
class GetInterviewHandler(IQueryHandler[GetInterviewQuery, InterviewDetailResponseDto]):
    def __init__(self, read_repository: IInterviewReadRepository) -> None:
        self._reads = read_repository

    async def execute(self, query: GetInterviewQuery) -> InterviewDetailResponseDto:
        item = await self._reads.find_item_by_id(query.interview_id)
        if item is None:
            raise InterviewNotFoundException(query.interview_id)
        viewer_role = resolve_interview_participant(item, query.requester_id)
        return InterviewDetailResponseMapper.to_dto(item, viewer_role)
