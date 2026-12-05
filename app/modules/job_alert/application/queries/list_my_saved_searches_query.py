from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.pagination import normalize_pagination
from app.modules.job_alert.application.dto.saved_search_response_dto import (
    SavedSearchResponseDto,
)
from app.modules.job_alert.application.mappers.saved_search_response_mapper import (
    SavedSearchResponseMapper,
)
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
)


@dataclass
class ListMySavedSearchesResult:
    saved_searches: list[SavedSearchResponseDto]
    total: int
    page: int
    limit: int


class ListMySavedSearchesQuery(Query[ListMySavedSearchesResult]):
    def __init__(self, user_id: str, page: int = 1, limit: int = 20) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit


@query_handler(ListMySavedSearchesQuery)
class ListMySavedSearchesHandler(
    IQueryHandler[ListMySavedSearchesQuery, ListMySavedSearchesResult]
):
    def __init__(self, saved_search_repository: ISavedSearchRepository) -> None:
        self._saved_searches = saved_search_repository

    async def execute(self, query: ListMySavedSearchesQuery) -> ListMySavedSearchesResult:
        p = normalize_pagination(query.page, query.limit)
        result = await self._saved_searches.find_all_by_user_id(
            query.user_id, skip=p.skip, take=p.limit
        )
        return ListMySavedSearchesResult(
            saved_searches=SavedSearchResponseMapper.to_dto_list(result.saved_searches),
            total=result.total,
            page=p.page,
            limit=p.limit,
        )
