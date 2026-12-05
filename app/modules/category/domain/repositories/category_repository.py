from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.category.domain.entities.category import Category


class ICategoryRepository(ABC):
    """Exported for other modules' adapters (the job module's CategoryLookupAdapter)."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Category | None: ...

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> list[Category]: ...
