"""Port of the NestJS bookmark-module specs (toggle command, list query)."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.modules.bookmark.application.commands.toggle_bookmark_command import (
    ToggleBookmarkCommand,
    ToggleBookmarkHandler,
)
from app.modules.bookmark.application.dto.bookmark_response_dto import BookmarkResponseDto
from app.modules.bookmark.application.ports.job_lookup_port import IJobLookupPort
from app.modules.bookmark.application.queries.list_bookmarks_query import (
    ListBookmarksHandler,
    ListBookmarksQuery,
)
from app.modules.bookmark.domain.entities.bookmark import Bookmark
from app.modules.bookmark.domain.exceptions.bookmark_exceptions import (
    BookmarkedJobNotFoundException,
)
from app.modules.bookmark.domain.repositories.bookmark_repository import (
    IBookmarkRepository,
    PaginatedBookmarks,
)
from app.modules.bookmark.infrastructure.adapters.job_lookup_adapter import JobLookupAdapter
from app.modules.job.domain.repositories.job_repository import IJobRepository


@pytest.fixture
def bookmarks() -> AsyncMock:
    return create_autospec(IBookmarkRepository, instance=True)


@pytest.fixture
def jobs() -> AsyncMock:
    port = create_autospec(IJobLookupPort, instance=True)
    port.exists.return_value = True
    return port


# ─── ToggleBookmarkHandler ───────────────────────────────


async def test_toggle_throws_when_the_job_does_not_exist(
    bookmarks: AsyncMock, jobs: AsyncMock
) -> None:
    jobs.exists.return_value = False
    handler = ToggleBookmarkHandler(bookmarks, jobs)

    with pytest.raises(BookmarkedJobNotFoundException) as info:
        await handler.execute(ToggleBookmarkCommand("user-1", "job-1"))

    assert info.value.code == "BOOKMARK_JOB_NOT_FOUND"
    assert info.value.message == 'Job with id "job-1" not found'
    bookmarks.find_by_user_id_and_job_id.assert_not_called()


async def test_toggle_deletes_an_existing_bookmark(bookmarks: AsyncMock, jobs: AsyncMock) -> None:
    bookmarks.find_by_user_id_and_job_id.return_value = Bookmark(
        id="bm-1", user_id="user-1", job_id="job-1"
    )
    handler = ToggleBookmarkHandler(bookmarks, jobs)

    result = await handler.execute(ToggleBookmarkCommand("user-1", "job-1"))

    assert result.bookmarked is False
    bookmarks.delete.assert_awaited_once_with("user-1", "job-1")
    bookmarks.save.assert_not_called()


async def test_toggle_saves_a_new_bookmark(bookmarks: AsyncMock, jobs: AsyncMock) -> None:
    bookmarks.find_by_user_id_and_job_id.return_value = None
    handler = ToggleBookmarkHandler(bookmarks, jobs)

    result = await handler.execute(ToggleBookmarkCommand("user-1", "job-1"))

    assert result.bookmarked is True
    saved = bookmarks.save.await_args.args[0]
    assert isinstance(saved, Bookmark)
    assert (saved.user_id, saved.job_id) == ("user-1", "job-1")
    bookmarks.delete.assert_not_called()


# ─── ListBookmarksHandler ────────────────────────────────


async def test_list_returns_an_empty_list(bookmarks: AsyncMock) -> None:
    bookmarks.find_all_by_user_id.return_value = PaginatedBookmarks(bookmarks=[], total=0)

    result = await ListBookmarksHandler(bookmarks).execute(ListBookmarksQuery("user-1"))

    assert result.bookmarks == []
    assert result.total == 0
    bookmarks.find_all_by_user_id.assert_awaited_once_with("user-1", skip=0, take=20)


async def test_list_maps_entities_and_carries_pagination(bookmarks: AsyncMock) -> None:
    created = datetime(2026, 1, 1)
    bookmark = Bookmark(id="bm-1", user_id="user-1", job_id="job-1", created_at=created)
    bookmarks.find_all_by_user_id.return_value = PaginatedBookmarks(bookmarks=[bookmark], total=1)

    result = await ListBookmarksHandler(bookmarks).execute(ListBookmarksQuery("user-1", 2, 10))

    bookmarks.find_all_by_user_id.assert_awaited_once_with("user-1", skip=10, take=10)
    assert result.bookmarks == [
        BookmarkResponseDto(id="bm-1", user_id="user-1", job_id="job-1", created_at=created)
    ]
    assert (result.total, result.page, result.limit) == (1, 2, 10)


async def test_list_normalizes_an_invalid_page(bookmarks: AsyncMock) -> None:
    bookmarks.find_all_by_user_id.return_value = PaginatedBookmarks(bookmarks=[], total=0)

    result = await ListBookmarksHandler(bookmarks).execute(ListBookmarksQuery("user-1", 0, 0))

    assert (result.page, result.limit) == (1, 10)
    bookmarks.find_all_by_user_id.assert_awaited_once_with("user-1", skip=0, take=10)


# ─── JobLookupAdapter ────────────────────────────────────


async def test_job_lookup_adapter_reports_existence() -> None:
    repo = create_autospec(IJobRepository, instance=True)
    adapter = JobLookupAdapter(repo)

    repo.find_by_id.return_value = None
    assert await adapter.exists("job-1") is False

    repo.find_by_id.return_value = object()
    assert await adapter.exists("job-1") is True
