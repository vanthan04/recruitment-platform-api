from __future__ import annotations

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.models import PermissionModel


class PermissionSqlAlchemyRepository:
    """Raw table access for permissions (PermissionPrismaRepository in NestJS)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_all(self) -> list[PermissionModel]:
        async with self._db.session() as s:
            stmt = select(PermissionModel).order_by(PermissionModel.name)
            return list((await s.scalars(stmt)).all())

    async def find_ids_in(self, ids: list[str]) -> list[str]:
        if not ids:
            return []
        async with self._db.session() as s:
            stmt = select(PermissionModel.id).where(PermissionModel.id.in_(ids))
            return list((await s.scalars(stmt)).all())

    async def find_id_by_name(self, name: str) -> str | None:
        async with self._db.session() as s:
            stmt = select(PermissionModel.id).where(PermissionModel.name == name)
            return (await s.scalars(stmt)).first()
