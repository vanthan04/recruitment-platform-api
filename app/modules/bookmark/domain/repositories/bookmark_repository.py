from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.bookmark.domain.entities.bookmark import Bookmark


@dataclass(frozen=True)
class PaginatedBookmarks:
    bookmarks: list[Bookmark]
    total: int


class IBookmarkRepository(ABC):
    @abstractmethod
    async def find_by_user_id_and_job_id(self, user_id: str, job_id: str) -> Bookmark | None: ...

    @abstractmethod
    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedBookmarks: ...

    @abstractmethod
    async def save(self, bookmark: Bookmark) -> Bookmark: ...

    @abstractmethod
    async def delete(self, user_id: str, job_id: str) -> None:
        """Idempotent: deleting a bookmark that is already gone is not an error."""
