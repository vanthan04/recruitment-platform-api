from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.permission.domain.exceptions.permission_exceptions import RoleNotFoundException
from app.modules.permission.domain.repositories.role_repository import (
    IRoleRepository,
    PermissionRecord,
)


class GetRolePermissionsQuery(Query[list[PermissionRecord]]):
    def __init__(self, role_id: str) -> None:
        self.role_id = role_id


@query_handler(GetRolePermissionsQuery)
class GetRolePermissionsHandler(IQueryHandler[GetRolePermissionsQuery, list[PermissionRecord]]):
    def __init__(self, role_repository: IRoleRepository) -> None:
        self._roles = role_repository

    async def execute(self, query: GetRolePermissionsQuery) -> list[PermissionRecord]:
        permissions = await self._roles.find_permissions_by_role_id(query.role_id)
        if permissions is None:
            raise RoleNotFoundException(query.role_id)
        return permissions
