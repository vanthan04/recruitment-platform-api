from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.job_alert.domain.entities.saved_search import SavedSearch


@dataclass(frozen=True)
class PaginatedSavedSearches:
    saved_searches: list[SavedSearch]
    total: int


class ISavedSearchRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> SavedSearch | None: ...

    @abstractmethod
    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedSavedSearches: ...

    @abstractmethod
    async def count_by_user_id(self, user_id: str) -> int: ...

    @abstractmethod
    async def find_batch(self, *, cursor: str | None, take: int) -> list[SavedSearch]:
        """Keyset-paginated batch ordered by id (after ``cursor``) — for the digest
        cron, which can't afford to load the whole table at once."""

    @abstractmethod
    async def save(self, saved_search: SavedSearch) -> SavedSearch: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...
