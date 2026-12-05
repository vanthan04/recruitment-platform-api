from __future__ import annotations

from app.modules.permission.domain.repositories.permission_repository import (
    IPermissionRepository,
)
from app.modules.permission.domain.repositories.role_repository import PermissionRecord
from app.modules.permission.infrastructure.persistence.sqlalchemy.permission_sqlalchemy_repository import (  # noqa: E501
    PermissionSqlAlchemyRepository,
)
from app.modules.permission.infrastructure.repositories.role_infra_repository import (
    to_permission_record,
)


class PermissionInfraRepository(IPermissionRepository):
    def __init__(self, permission_sql: PermissionSqlAlchemyRepository) -> None:
        self._sql = permission_sql

    async def find_all(self) -> list[PermissionRecord]:
        return [to_permission_record(p) for p in await self._sql.find_all()]

    async def find_existing_ids(self, ids: list[str]) -> set[str]:
        return set(await self._sql.find_ids_in(ids))

    async def find_id_by_name(self, name: str) -> str | None:
        return await self._sql.find_id_by_name(name)
