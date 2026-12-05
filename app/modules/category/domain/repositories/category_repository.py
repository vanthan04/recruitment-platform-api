from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.category.domain.entities.category import Category


class ICategoryRepository(ABC):
    """Category repository port. Exported for the job module's CategoryLookupAdapter."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Category | None: ...

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> list[Category]: ...

    @abstractmethod
    async def exists_by_slug(self, slug: str) -> bool: ...

    @abstractmethod
    async def find_all(self) -> list[Category]: ...

    @abstractmethod
    async def count_referencing_jobs(self, category_id: str) -> int:
        """How many (non-deleted) jobs reference this category: Job.categoryId is
        ON DELETE SET NULL, so deleting it would silently un-categorize them."""

    @abstractmethod
    async def save(self, category: Category) -> Category: ...

    @abstractmethod
    async def update(self, category: Category) -> Category: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...
