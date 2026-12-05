from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.slug import generate_unique_slug
from app.modules.category.application.dto.category_response_dto import CategoryResponseDto
from app.modules.category.application.mappers.category_response_mapper import (
    CategoryResponseMapper,
)
from app.modules.category.domain.entities.category import Category
from app.modules.category.domain.repositories.category_repository import ICategoryRepository


class CreateCategoryCommand(Command[CategoryResponseDto]):
    def __init__(self, name: str) -> None:
        self.name = name


@command_handler(CreateCategoryCommand)
class CreateCategoryHandler(ICommandHandler[CreateCategoryCommand, CategoryResponseDto]):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._repository = category_repository

    async def execute(self, command: CreateCategoryCommand) -> CategoryResponseDto:
        slug = await generate_unique_slug(command.name, self._repository.exists_by_slug)
        saved = await self._repository.save(Category(name=command.name, slug=slug))
        return CategoryResponseMapper.to_dto(saved)
