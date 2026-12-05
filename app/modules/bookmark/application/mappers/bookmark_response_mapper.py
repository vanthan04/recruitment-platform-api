from __future__ import annotations

from app.modules.bookmark.application.dto.bookmark_response_dto import BookmarkResponseDto
from app.modules.bookmark.domain.entities.bookmark import Bookmark


class BookmarkResponseMapper:
    @staticmethod
    def to_dto(bookmark: Bookmark) -> BookmarkResponseDto:
        return BookmarkResponseDto(
            id=bookmark.id,
            user_id=bookmark.user_id,
            job_id=bookmark.job_id,
            created_at=bookmark.created_at,
        )

    @staticmethod
    def to_dto_list(bookmarks: list[Bookmark]) -> list[BookmarkResponseDto]:
        return [BookmarkResponseMapper.to_dto(b) for b in bookmarks]
