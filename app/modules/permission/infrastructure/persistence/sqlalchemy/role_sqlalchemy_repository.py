from __future__ import annotations

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import selectinload

from app.common.database.database import Database
from app.common.database.models import RoleModel, RolePermissionModel


class RoleSqlAlchemyRepository:
    """Raw table access for roles (RolePrismaRepository in NestJS)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_all(self) -> list[RoleModel]:
        async with self._db.session() as s:
            return list((await s.scalars(select(RoleModel).order_by(RoleModel.name))).all())

    async def find_by_id(self, id: str) -> RoleModel | None:
        async with self._db.session() as s:
            return await s.get(RoleModel, id)

    async def find_by_name_with_permissions(self, name: str) -> RoleModel | None:
        return await self._find_with_permissions(RoleModel.name == name)

    async def find_by_id_with_permissions(self, id: str) -> RoleModel | None:
        return await self._find_with_permissions(RoleModel.id == id)

    async def _find_with_permissions(self, condition) -> RoleModel | None:  # type: ignore[no-untyped-def]
        stmt = (
            select(RoleModel)
            .where(condition)
            .options(
                selectinload(RoleModel.role_permissions).selectinload(
                    RolePermissionModel.permission
                )
            )
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def role_grants_permission_id(self, role_id: str, permission_id: str) -> bool:
        async with self._db.session() as s:
            return await s.get(RolePermissionModel, (role_id, permission_id)) is not None

    async def count_other_roles_granting_permission_id(
        self, permission_id: str, excluding_role_id: str
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(RolePermissionModel)
            .where(
                RolePermissionModel.permission_id == permission_id,
                RolePermissionModel.role_id != excluding_role_id,
            )
        )
        async with self._db.session() as s:
            return int((await s.execute(stmt)).scalar_one())

    async def replace_permissions(self, role_id: str, permission_ids: list[str]) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                delete(RolePermissionModel).where(RolePermissionModel.role_id == role_id)
            )
            if permission_ids:
                await s.execute(
                    insert(RolePermissionModel),
                    [{"role_id": role_id, "permission_id": pid} for pid in permission_ids],
                )
