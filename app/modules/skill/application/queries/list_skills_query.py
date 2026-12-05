from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from app.modules.skill.application.mappers.skill_response_mapper import (
    SkillResponseMapper,
)
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


class ListSkillsQuery(Query[list[SkillResponseDto]]):
    pass


@query_handler(ListSkillsQuery)
class ListSkillsHandler(IQueryHandler[ListSkillsQuery, list[SkillResponseDto]]):
    def __init__(self, skill_repository: ISkillRepository) -> None:
        self._repository = skill_repository

    async def execute(self, query: ListSkillsQuery) -> list[SkillResponseDto]:
        return SkillResponseMapper.to_dto_list(await self._repository.find_all())
