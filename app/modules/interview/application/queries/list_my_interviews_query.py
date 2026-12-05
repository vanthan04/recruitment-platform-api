from __future__ import annotations

from dataclasses import dataclass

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
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
    ListInterviewsFilter,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus


@dataclass(frozen=True)
class ListMyInterviewsResult:
    interviews: list[InterviewDetailResponseDto]
    total: int
    page: int
    limit: int


class ListMyInterviewsQuery(Query[ListMyInterviewsResult]):
    def __init__(
        self,
        user_id: str,
        page: int,
        limit: int,
        status: InterviewStatus | None = None,
        upcoming: bool | None = None,
        in_progress: bool | None = None,
    ) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit
        self.status = status
        self.upcoming = upcoming
        self.in_progress = in_progress


@query_handler(ListMyInterviewsQuery)
class ListMyInterviewsHandler(IQueryHandler[ListMyInterviewsQuery, ListMyInterviewsResult]):
    def __init__(self, read_repository: IInterviewReadRepository) -> None:
        self._reads = read_repository

    async def execute(self, query: ListMyInterviewsQuery) -> ListMyInterviewsResult:
        result = await self._reads.find_for_participant(
            ListInterviewsFilter(
                user_id=query.user_id,
                status=query.status,
                upcoming=query.upcoming,
                in_progress=query.in_progress,
                page=query.page,
                limit=query.limit,
            )
        )
        return ListMyInterviewsResult(
            interviews=[
                InterviewDetailResponseMapper.to_dto(
                    item, resolve_interview_participant(item, query.user_id)
                )
                for item in result.items
            ],
            total=result.total,
            page=query.page,
            limit=query.limit,
        )
