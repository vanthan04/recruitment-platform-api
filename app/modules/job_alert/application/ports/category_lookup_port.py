from __future__ import annotations

from abc import ABC, abstractmethod


class IJobAlertCategoryLookupPort(ABC):
    @abstractmethod
    async def exists(self, category_id: str) -> bool: ...
