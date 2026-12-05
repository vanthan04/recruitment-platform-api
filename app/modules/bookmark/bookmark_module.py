from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.bookmark.application.commands.toggle_bookmark_command import (
    ToggleBookmarkHandler,
)
from app.modules.bookmark.application.ports.job_lookup_port import IJobLookupPort
from app.modules.bookmark.application.queries.list_bookmarks_query import ListBookmarksHandler
from app.modules.bookmark.domain.repositories.bookmark_repository import IBookmarkRepository
from app.modules.bookmark.infrastructure.adapters.job_lookup_adapter import JobLookupAdapter
from app.modules.bookmark.infrastructure.persistence.sqlalchemy.bookmark_sqlalchemy_repository import (  # noqa: E501
    BookmarkSqlAlchemyRepository,
)
from app.modules.bookmark.presentation.controllers.bookmark_controller import (
    bookmark_controller,
)


def _providers(container: Container) -> None:
    container.bind(IBookmarkRepository, BookmarkSqlAlchemyRepository)
    container.bind(IJobLookupPort, JobLookupAdapter)


bookmark_module = Module(
    name="bookmark",
    providers=_providers,
    command_handlers=[ToggleBookmarkHandler],
    query_handlers=[ListBookmarksHandler],
    controllers=[bookmark_controller],
)
