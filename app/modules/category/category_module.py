from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.category.infrastructure.persistence.sqlalchemy.category_sqlalchemy_repository import (  # noqa: E501
    CategorySqlAlchemyRepository,
)


def _providers(container: Container) -> None:
    # Only the repository read by the job lookup adapter is ported so far; the
    # category endpoints still run on the NestJS backend.
    container.bind(ICategoryRepository, CategorySqlAlchemyRepository)


category_module = Module(name="category", providers=_providers)
