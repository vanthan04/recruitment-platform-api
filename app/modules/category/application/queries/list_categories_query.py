from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.category.application.dto.category_response_dto import CategoryResponseDto
from app.modules.category.application.mappers.category_response_mapper import (
    CategoryResponseMapper,
)
from app.modules.category.domain.repositories.category_repository import ICategoryRepository


class ListCategoriesQuery(Query[list[CategoryResponseDto]]):
    pass


@query_handler(ListCategoriesQuery)
class ListCategoriesHandler(IQueryHandler[ListCategoriesQuery, list[CategoryResponseDto]]):
    def __init__(self, category_repository: ICategoryRepository) -> None:
        self._repository = category_repository

    async def execute(self, query: ListCategoriesQuery) -> list[CategoryResponseDto]:
        return CategoryResponseMapper.to_dto_list(await self._repository.find_all())
