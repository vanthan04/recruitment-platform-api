from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.user.application.dto.user_response_dto import UserResponseDto
from app.modules.user.application.mappers.user_response_mapper import UserResponseMapper
from app.modules.user.domain.exceptions.user_exceptions import UserNotFoundException
from app.modules.user.domain.repositories.user_repository import IUserRepository


class GetMyProfileQuery(Query[UserResponseDto]):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


@query_handler(GetMyProfileQuery)
class GetMyProfileHandler(IQueryHandler[GetMyProfileQuery, UserResponseDto]):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def execute(self, query: GetMyProfileQuery) -> UserResponseDto:
        user = await self._users.find_by_id_with_profile(query.user_id)
        if user is None:
            raise UserNotFoundException(query.user_id)
        return UserResponseMapper.to_dto(user)
