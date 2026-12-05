"""Single SQLAlchemy implementation of ICategoryRepository.

A name + slug lookup table has no second persistence implementation to justify
the infra-repository / sqlalchemy-repository / mapper split the bigger modules
use, so this one class does all three (as CategoryPrismaRepository did)."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import CategoryModel, JobModel
from app.common.utils.time import utcnow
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

    async def exists_by_slug(self, slug: str) -> bool:
        async with self._db.session() as s:
            found = await s.scalar(select(CategoryModel.id).where(CategoryModel.slug == slug))
        return found is not None

    async def find_all(self) -> list[Category]:
        async with self._db.session() as s:
            rows = (await s.scalars(select(CategoryModel).order_by(CategoryModel.name.asc()))).all()
            return [_to_domain(r) for r in rows]

    async def count_referencing_jobs(self, category_id: str) -> int:
        # Reads the job tables directly instead of a port into the job module:
        # job already depends on category, a port the other way would be a cycle.
        stmt = (
            select(func.count())
            .select_from(JobModel)
            .where(JobModel.category_id == category_id, JobModel.deleted_at.is_(None))
        )
        async with self._db.session() as s:
            return int((await s.execute(stmt)).scalar_one())

    async def save(self, category: Category) -> Category:
        async with self._db.transaction() as s:
            now = utcnow()
            row = CategoryModel(
                id=str(uuid.uuid4()),
                name=category.name,
                slug=category.slug,
                created_at=now,
                updated_at=now,
            )
            s.add(row)
            await s.flush()
            return _to_domain(row)

    async def update(self, category: Category) -> Category:
        async with self._db.transaction() as s:
            row = await s.get(CategoryModel, category.id)
            if row is None:
                raise RecordNotFoundError(f"Category {category.id} not found")
            row.name = category.name
            row.slug = category.slug
            row.updated_at = utcnow()
            await s.flush()
            return _to_domain(row)

    async def delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(delete(CategoryModel).where(CategoryModel.id == id))
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Category {id} not found")
