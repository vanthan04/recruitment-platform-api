from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class CvLookupResult:
    id: str
    user_id: str
    is_published: bool
    is_deleted: bool


class ICvLookupPort(ABC):
    """What the application module needs from the cv module."""

    @abstractmethod
    async def find_by_id(self, cv_id: str) -> CvLookupResult | None: ...
