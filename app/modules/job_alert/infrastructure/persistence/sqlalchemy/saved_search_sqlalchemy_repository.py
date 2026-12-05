"""Single SQLAlchemy implementation of ISavedSearchRepository (one table, no
second persistence implementation — as for bookmarks, no infra/mapper split)."""

from __future__ import annotations

from sqlalchemy import delete, func, select

from app.common.database.database import Database
from app.common.database.models import SavedSearchModel
from app.common.database.models.job import EmploymentTypeColumn, WorkModeColumn
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.work_mode import WorkMode
from app.modules.job_alert.domain.entities.saved_search import SavedSearch
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
    PaginatedSavedSearches,
)


def _to_domain(raw: SavedSearchModel) -> SavedSearch:
    return SavedSearch(
        id=raw.id,
        user_id=raw.user_id,
        keyword=raw.keyword,
        location=raw.location,
        category_id=raw.category_id,
        employment_type=EmploymentType(raw.employment_type) if raw.employment_type else None,
        work_mode=WorkMode(raw.work_mode) if raw.work_mode else None,
        created_at=raw.created_at,
        updated_at=raw.created_at,
    )


class SavedSearchSqlAlchemyRepository(ISavedSearchRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> SavedSearch | None:
        async with self._db.session() as s:
            raw = await s.get(SavedSearchModel, id)
            return _to_domain(raw) if raw else None

    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedSavedSearches:
        where = SavedSearchModel.user_id == user_id
        async with self._db.session() as s:
            rows = (
                await s.scalars(
                    select(SavedSearchModel)
                    .where(where)
                    .order_by(SavedSearchModel.created_at.desc())
                    .offset(skip)
                    .limit(take)
                )
            ).all()
            total = await s.scalar(select(func.count()).select_from(SavedSearchModel).where(where))
        return PaginatedSavedSearches(
            saved_searches=[_to_domain(r) for r in rows], total=total or 0
        )

    async def count_by_user_id(self, user_id: str) -> int:
        async with self._db.session() as s:
            total = await s.scalar(
                select(func.count())
                .select_from(SavedSearchModel)
                .where(SavedSearchModel.user_id == user_id)
            )
        return total or 0

    async def find_batch(self, *, cursor: str | None, take: int) -> list[SavedSearch]:
        # Prisma's `cursor: {id}, skip: 1` over `orderBy: {id: asc}`.
        stmt = select(SavedSearchModel).order_by(SavedSearchModel.id.asc()).limit(take)
        if cursor is not None:
            stmt = stmt.where(SavedSearchModel.id > cursor)
        async with self._db.session() as s:
            return [_to_domain(r) for r in (await s.scalars(stmt)).all()]

    async def save(self, saved_search: SavedSearch) -> SavedSearch:
        async with self._db.transaction() as s:
            raw = SavedSearchModel(
                id=saved_search.id,
                user_id=saved_search.user_id,
                keyword=saved_search.keyword,
                location=saved_search.location,
                category_id=saved_search.category_id,
                employment_type=EmploymentTypeColumn(saved_search.employment_type)
                if saved_search.employment_type
                else None,
                work_mode=WorkModeColumn(saved_search.work_mode)
                if saved_search.work_mode
                else None,
            )
            s.add(raw)
            await s.flush()
            return _to_domain(raw)

    async def delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(delete(SavedSearchModel).where(SavedSearchModel.id == id))
