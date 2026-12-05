from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.pagination import normalize_pagination
from app.modules.application.application.dto.application_response_dto import (
    ApplicationResponseDto,
)
from app.modules.application.application.mappers.application_response_mapper import (
    ApplicationResponseMapper,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


@dataclass
class ListMyApplicationsResult:
    applications: list[ApplicationResponseDto]
    total: int
    page: int
    limit: int


class ListMyApplicationsQuery(Query[ListMyApplicationsResult]):
    def __init__(self, user_id: str, page: int = 1, limit: int = 20) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit


@query_handler(ListMyApplicationsQuery)
class ListMyApplicationsHandler(IQueryHandler[ListMyApplicationsQuery, ListMyApplicationsResult]):
    def __init__(self, application_repository: IJobApplicationRepository) -> None:
        self._applications = application_repository

    async def execute(self, query: ListMyApplicationsQuery) -> ListMyApplicationsResult:
        p = normalize_pagination(query.page, query.limit)
        result = await self._applications.find_all_by_user_id(
            query.user_id, skip=p.skip, take=p.limit
        )
        return ListMyApplicationsResult(
            applications=ApplicationResponseMapper.to_dto_list(result.applications),
            total=result.total,
            page=p.page,
            limit=p.limit,
        )
