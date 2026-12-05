from __future__ import annotations

from datetime import datetime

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

    async def find_all_by_user_id(self, user_id: str) -> list[Cv]:
        return [CvMapper.to_domain(r) for r in await self._cvs.find_all_by_user_id(user_id)]

    async def find_soft_deleted_before(self, cutoff: datetime) -> list[Cv]:
        return [CvMapper.to_domain(r) for r in await self._cvs.find_soft_deleted_before(cutoff)]

    async def save(self, cv: Cv) -> Cv:
        return CvMapper.to_domain(await self._cvs.create(CvMapper.to_persistence(cv)))

    async def update(self, cv: Cv) -> Cv:
        return CvMapper.to_domain(await self._cvs.update(cv.id, CvMapper.to_persistence(cv)))

    async def delete(self, id: str) -> None:
        await self._cvs.hard_delete(id)

    async def soft_delete(self, id: str) -> None:
        await self._cvs.soft_delete(id)

    async def has_recruiter_access(self, cv_id: str, recruiter_id: str) -> bool:
        return await self._cvs.has_recruiter_access(cv_id, recruiter_id)

    async def has_active_application_reference(self, cv_id: str) -> bool:
        return await self._cvs.has_active_application_reference(cv_id)
