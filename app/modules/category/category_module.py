from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.category.application.commands.create_category_command import (
    CreateCategoryHandler,
)
from app.modules.category.application.commands.delete_category_command import (
    DeleteCategoryHandler,
)
from app.modules.category.application.commands.update_category_command import (
    UpdateCategoryHandler,
)
from app.modules.category.application.queries.list_categories_query import (
    ListCategoriesHandler,
)
from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.category.infrastructure.persistence.sqlalchemy.category_sqlalchemy_repository import (  # noqa: E501
    CategorySqlAlchemyRepository,
)
from app.modules.category.presentation.controllers.category_controller import (
    category_controller,
)


def _providers(container: Container) -> None:
    # Exported: the job module's CategoryLookupAdapter wraps it.
    container.bind(ICategoryRepository, CategorySqlAlchemyRepository)


category_module = Module(
    name="category",
    providers=_providers,
    command_handlers=[CreateCategoryHandler, UpdateCategoryHandler, DeleteCategoryHandler],
    query_handlers=[ListCategoriesHandler],
    controllers=[category_controller],
)
