from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.category.application.dto.category_response_dto import CategoryResponseDto
from app.modules.category.application.mappers.category_response_mapper import (
    CategoryResponseMapper,
)
from app.modules.category.domain.exceptions.category_exceptions import CategoryNotFoundException
from app.modules.category.domain.repositories.category_repository import ICategoryRepository


class UpdateCategoryCommand(Command[CategoryResponseDto]):
    def __init__(self, category_id: str, name: str | None) -> None:
        self.category_id = category_id
        self.name = name


@command_handler(UpdateCategoryCommand)
class UpdateCategoryHandler(ICommandHandler[UpdateCategoryCommand, CategoryResponseDto]):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._repository = category_repository

    async def execute(self, command: UpdateCategoryCommand) -> CategoryResponseDto:
        item = await self._repository.find_by_id(command.category_id)
        if item is None:
            raise CategoryNotFoundException(command.category_id)

        # The slug is kept on rename, as in NestJS. A missing name leaves the
        # category as it is (Prisma ignored `undefined`).
        if command.name is not None:
            item.update_name(command.name)

        updated = await self._repository.update(item)
        return CategoryResponseMapper.to_dto(updated)
