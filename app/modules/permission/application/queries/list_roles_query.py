from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.permission.domain.repositories.role_repository import IRoleRepository, RoleRecord


class ListRolesQuery(Query[list[RoleRecord]]):
    pass


@query_handler(ListRolesQuery)
class ListRolesHandler(IQueryHandler[ListRolesQuery, list[RoleRecord]]):
    def __init__(self, role_repository: IRoleRepository) -> None:
        self._roles = role_repository

    async def execute(self, query: ListRolesQuery) -> list[RoleRecord]:
        return await self._roles.find_all()
