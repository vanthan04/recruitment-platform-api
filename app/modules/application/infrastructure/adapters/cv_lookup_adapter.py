from __future__ import annotations

from app.modules.application.application.ports.cv_lookup_port import (
    CvLookupResult,
    ICvLookupPort,
)
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


class CvLookupAdapter(ICvLookupPort):
    def __init__(self, cv_repository: ICvRepository) -> None:
        self._cvs = cv_repository

    async def find_by_id(self, cv_id: str) -> CvLookupResult | None:
        cv = await self._cvs.find_by_id(cv_id)
        if cv is None:
            return None
        return CvLookupResult(
            id=cv.id, user_id=cv.user_id, is_published=cv.is_published, is_deleted=cv.is_deleted
        )
