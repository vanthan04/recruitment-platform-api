from __future__ import annotations

from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.infrastructure.persistence.mappers.cv_mapper import CvMapper
from app.modules.cv.infrastructure.persistence.sqlalchemy.cv_sqlalchemy_repository import (
    CvSqlAlchemyRepository,
)


class CvInfraRepository(ICvRepository):
    def __init__(self, cv_sqlalchemy: CvSqlAlchemyRepository) -> None:
        self._cvs = cv_sqlalchemy

    async def find_by_id(self, id: str) -> Cv | None:
        raw = await self._cvs.find_by_id(id)
        return CvMapper.to_domain(raw) if raw else None
