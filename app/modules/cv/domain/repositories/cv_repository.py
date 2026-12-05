from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.cv.domain.entities.cv import Cv


class ICvRepository(ABC):
    """Subset of the NestJS ICvRepository: the rest arrives with the cv module."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Cv | None:
        """A CV that is not soft-deleted, or ``None``."""
