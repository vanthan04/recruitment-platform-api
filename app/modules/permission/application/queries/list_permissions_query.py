from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.permission.domain.repositories.permission_repository import (
    IPermissionRepository,
)
from app.modules.permission.domain.repositories.role_repository import PermissionRecord


class ListPermissionsQuery(Query[list[PermissionRecord]]):
    pass


@query_handler(ListPermissionsQuery)
class ListPermissionsHandler(IQueryHandler[ListPermissionsQuery, list[PermissionRecord]]):
    def __init__(self, permission_repository: IPermissionRepository) -> None:
        self._permissions = permission_repository

    async def execute(self, query: ListPermissionsQuery) -> list[PermissionRecord]:
        return await self._permissions.find_all()
