from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.slug import generate_unique_slug
from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from app.modules.skill.application.mappers.skill_response_mapper import (
    SkillResponseMapper,
)
from app.modules.skill.domain.entities.skill import Skill
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


class CreateSkillCommand(Command[SkillResponseDto]):
    def __init__(self, name: str) -> None:
        self.name = name


@command_handler(CreateSkillCommand)
class CreateSkillHandler(ICommandHandler[CreateSkillCommand, SkillResponseDto]):
    def __init__(self, skill_repository: ISkillRepository) -> None:
        self._repository = skill_repository

    async def execute(self, command: CreateSkillCommand) -> SkillResponseDto:
        slug = await generate_unique_slug(command.name, self._repository.exists_by_slug)
        saved = await self._repository.save(Skill(name=command.name, slug=slug))
        return SkillResponseMapper.to_dto(saved)
