from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.permission.domain.exceptions.permission_exceptions import RoleNotFoundException
from app.modules.permission.domain.repositories.role_repository import IRoleRepository, RoleRecord


class GetRoleQuery(Query[RoleRecord]):
    def __init__(self, role_id: str) -> None:
        self.role_id = role_id


@query_handler(GetRoleQuery)
class GetRoleHandler(IQueryHandler[GetRoleQuery, RoleRecord]):
    def __init__(self, role_repository: IRoleRepository) -> None:
        self._roles = role_repository

    async def execute(self, query: GetRoleQuery) -> RoleRecord:
        role = await self._roles.find_by_id(query.role_id)
        if role is None:
            raise RoleNotFoundException(query.role_id)
        return role
