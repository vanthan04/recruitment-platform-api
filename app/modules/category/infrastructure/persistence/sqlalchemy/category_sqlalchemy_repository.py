from __future__ import annotations

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.models import CategoryModel
from app.modules.category.domain.entities.category import Category
from app.modules.category.domain.repositories.category_repository import ICategoryRepository


def _to_domain(raw: CategoryModel) -> Category:
    return Category(
        id=raw.id,
        name=raw.name,
        slug=raw.slug,
        created_at=raw.created_at,
        updated_at=raw.updated_at,
    )


class CategorySqlAlchemyRepository(ICategoryRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> Category | None:
        async with self._db.session() as s:
            raw = await s.get(CategoryModel, id)
            return _to_domain(raw) if raw else None

    async def find_many_by_ids(self, ids: list[str]) -> list[Category]:
        if not ids:
            return []
        async with self._db.session() as s:
            rows = (await s.scalars(select(CategoryModel).where(CategoryModel.id.in_(ids)))).all()
            return [_to_domain(r) for r in rows]
