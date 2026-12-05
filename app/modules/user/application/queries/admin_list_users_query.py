from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.pagination import normalize_pagination
from app.modules.user.application.dto.user_response_dto import UserResponseDto
from app.modules.user.application.mappers.user_response_mapper import UserResponseMapper
from app.modules.user.domain.repositories.user_repository import IUserRepository


@dataclass
class AdminListUsersResult:
    users: list[UserResponseDto]
    total: int
    page: int
    limit: int


class AdminListUsersQuery(Query[AdminListUsersResult]):
    def __init__(self, page: int = 1, limit: int = 10) -> None:
        self.page = page
        self.limit = limit


@query_handler(AdminListUsersQuery)
class AdminListUsersHandler(IQueryHandler[AdminListUsersQuery, AdminListUsersResult]):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def execute(self, query: AdminListUsersQuery) -> AdminListUsersResult:
        normalized = normalize_pagination(query.page, query.limit)
        result = await self._users.find_all_paginated(normalized.page, normalized.limit)
        return AdminListUsersResult(
            users=UserResponseMapper.to_dto_list(result.users),
            total=result.total,
            page=normalized.page,
            limit=normalized.limit,
        )
