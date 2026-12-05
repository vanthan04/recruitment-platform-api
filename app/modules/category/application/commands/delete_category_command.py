from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.category.domain.exceptions.category_exceptions import (
    CategoryInUseException,
    CategoryNotFoundException,
)
from app.modules.category.domain.repositories.category_repository import ICategoryRepository


class DeleteCategoryCommand(Command[None]):
    def __init__(self, category_id: str) -> None:
        self.category_id = category_id


@command_handler(DeleteCategoryCommand)
class DeleteCategoryHandler(ICommandHandler[DeleteCategoryCommand, None]):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._repository = category_repository

    async def execute(self, command: DeleteCategoryCommand) -> None:
        if await self._repository.find_by_id(command.category_id) is None:
            raise CategoryNotFoundException(command.category_id)

        # Hard delete of a shared taxonomy entry: refuse while jobs still use it
        # instead of silently changing those jobs with no confirmation or audit trail.
        job_count = await self._repository.count_referencing_jobs(command.category_id)
        if job_count > 0:
            raise CategoryInUseException(job_count)

        await self._repository.delete(command.category_id)
