from __future__ import annotations

from app.common.database.models import PermissionModel, RoleModel
from app.modules.permission.domain.repositories.role_repository import (
    IRoleRepository,
    PermissionRecord,
    RoleRecord,
)
from app.modules.permission.infrastructure.persistence.sqlalchemy.role_sqlalchemy_repository import (  # noqa: E501
    RoleSqlAlchemyRepository,
)


def to_role_record(row: RoleModel) -> RoleRecord:
    return RoleRecord(
        id=row.id,
        name=row.name,
        description=row.description,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def to_permission_record(row: PermissionModel) -> PermissionRecord:
    return PermissionRecord(
        id=row.id,
        name=row.name,
        description=row.description,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class RoleInfraRepository(IRoleRepository):
    def __init__(self, role_sql: RoleSqlAlchemyRepository) -> None:
        self._sql = role_sql

    async def find_all(self) -> list[RoleRecord]:
        return [to_role_record(r) for r in await self._sql.find_all()]

    async def find_by_id(self, id: str) -> RoleRecord | None:
        row = await self._sql.find_by_id(id)
        return to_role_record(row) if row else None

    async def find_permission_names_by_role_name(self, role_name: str) -> list[str] | None:
        role = await self._sql.find_by_name_with_permissions(role_name)
        if role is None:
            return None
        return [rp.permission.name for rp in role.role_permissions]

    async def find_permissions_by_role_id(self, role_id: str) -> list[PermissionRecord] | None:
        role = await self._sql.find_by_id_with_permissions(role_id)
        if role is None:
            return None
        return [to_permission_record(rp.permission) for rp in role.role_permissions]

    async def role_grants_permission_id(self, role_id: str, permission_id: str) -> bool:
        return await self._sql.role_grants_permission_id(role_id, permission_id)

    async def count_other_roles_granting_permission_id(
        self, permission_id: str, excluding_role_id: str
    ) -> int:
        return await self._sql.count_other_roles_granting_permission_id(
            permission_id, excluding_role_id
        )

    async def replace_permissions(self, role_id: str, permission_ids: list[str]) -> None:
        await self._sql.replace_permissions(role_id, permission_ids)
