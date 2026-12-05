from __future__ import annotations

from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.job.application.ports.category_lookup_port import (
    ICategoryLookupPort,
    JobCategorySummary,
)


class CategoryLookupAdapter(ICategoryLookupPort):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._categories = category_repository

    async def exists(self, category_id: str) -> bool:
        return await self._categories.find_by_id(category_id) is not None

    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobCategorySummary]:
        categories = await self._categories.find_many_by_ids(list(dict.fromkeys(ids)))
        return {c.id: JobCategorySummary(id=c.id, name=c.name, slug=c.slug) for c in categories}
