from __future__ import annotations

from app.modules.category.application.dto.category_response_dto import CategoryResponseDto
from app.modules.category.domain.entities.category import Category


class CategoryResponseMapper:
    @staticmethod
    def to_dto(category: Category) -> CategoryResponseDto:
        return CategoryResponseDto(
            id=category.id,
            name=category.name,
            slug=category.slug,
            created_at=category.created_at,
            updated_at=category.updated_at,
        )

    @staticmethod
    def to_dto_list(items: list[Category]) -> list[CategoryResponseDto]:
        return [CategoryResponseMapper.to_dto(item) for item in items]
