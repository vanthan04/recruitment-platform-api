from __future__ import annotations

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.models import CvModel


class CvSqlAlchemyRepository:
    """Raw access to the cvs table (CvPrismaRepository in NestJS)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> CvModel | None:
        stmt = select(CvModel).where(CvModel.id == id, CvModel.deleted_at.is_(None))
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()
