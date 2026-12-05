from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from app.modules.skill.application.mappers.skill_response_mapper import (
    SkillResponseMapper,
)
from app.modules.skill.domain.exceptions.skill_exceptions import SkillNotFoundException
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


class UpdateSkillCommand(Command[SkillResponseDto]):
    def __init__(self, skill_id: str, name: str | None) -> None:
        self.skill_id = skill_id
        self.name = name


@command_handler(UpdateSkillCommand)
class UpdateSkillHandler(ICommandHandler[UpdateSkillCommand, SkillResponseDto]):
    def __init__(self, skill_repository: ISkillRepository) -> None:
        self._repository = skill_repository

    async def execute(self, command: UpdateSkillCommand) -> SkillResponseDto:
        item = await self._repository.find_by_id(command.skill_id)
        if item is None:
            raise SkillNotFoundException(command.skill_id)

        # The slug is kept on rename, as in NestJS. A missing name leaves the
        # skill as it is (Prisma ignored `undefined`).
        if command.name is not None:
            item.update_name(command.name)

        updated = await self._repository.update(item)
        return SkillResponseMapper.to_dto(updated)
