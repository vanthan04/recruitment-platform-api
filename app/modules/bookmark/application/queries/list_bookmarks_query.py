from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.pagination import normalize_pagination
from app.modules.bookmark.application.dto.bookmark_response_dto import BookmarkResponseDto
from app.modules.bookmark.application.mappers.bookmark_response_mapper import (
    BookmarkResponseMapper,
)
from app.modules.bookmark.domain.repositories.bookmark_repository import IBookmarkRepository


@dataclass
class ListBookmarksResult:
    bookmarks: list[BookmarkResponseDto]
    total: int
    page: int
    limit: int


class ListBookmarksQuery(Query[ListBookmarksResult]):
    def __init__(self, user_id: str, page: int = 1, limit: int = 20) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit


@query_handler(ListBookmarksQuery)
class ListBookmarksHandler(IQueryHandler[ListBookmarksQuery, ListBookmarksResult]):
    def __init__(self, bookmark_repository: IBookmarkRepository) -> None:
        self._bookmarks = bookmark_repository

    async def execute(self, query: ListBookmarksQuery) -> ListBookmarksResult:
        p = normalize_pagination(query.page, query.limit)
        result = await self._bookmarks.find_all_by_user_id(query.user_id, skip=p.skip, take=p.limit)
        return ListBookmarksResult(
            bookmarks=BookmarkResponseMapper.to_dto_list(result.bookmarks),
            total=result.total,
            page=p.page,
            limit=p.limit,
        )
