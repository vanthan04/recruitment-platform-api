from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.skill.domain.exceptions.skill_exceptions import (
    SkillInUseException,
    SkillNotFoundException,
)
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


class DeleteSkillCommand(Command[None]):
    def __init__(self, skill_id: str) -> None:
        self.skill_id = skill_id


@command_handler(DeleteSkillCommand)
class DeleteSkillHandler(ICommandHandler[DeleteSkillCommand, None]):
    def __init__(self, skill_repository: ISkillRepository) -> None:
        self._repository = skill_repository

    async def execute(self, command: DeleteSkillCommand) -> None:
        if await self._repository.find_by_id(command.skill_id) is None:
            raise SkillNotFoundException(command.skill_id)

        # Hard delete of a shared taxonomy entry: refuse while jobs still use it
        # instead of silently changing those jobs with no confirmation or audit trail.
        job_count = await self._repository.count_referencing_jobs(command.skill_id)
        if job_count > 0:
            raise SkillInUseException(job_count)

        await self._repository.delete(command.skill_id)
