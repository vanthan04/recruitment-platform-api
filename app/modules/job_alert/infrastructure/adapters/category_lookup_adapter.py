from __future__ import annotations

from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.job_alert.application.ports.category_lookup_port import (
    IJobAlertCategoryLookupPort,
)


class JobAlertCategoryLookupAdapter(IJobAlertCategoryLookupPort):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._categories = category_repository

    async def exists(self, category_id: str) -> bool:
        return await self._categories.find_by_id(category_id) is not None
