"""HTTP contract of /bookmarks."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.modules.bookmark.domain.entities.bookmark import Bookmark
from app.modules.bookmark.domain.repositories.bookmark_repository import (
    IBookmarkRepository,
    PaginatedBookmarks,
)

from .conftest import GRANTS, Mocks, bearer

BASE = "/api/v1/bookmarks"


@pytest.fixture(autouse=True)
def bookmark_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.CANDIDATE] = frozenset(
        p.value for p in (Permission.BOOKMARK_MANAGE, Permission.BOOKMARK_READ)
    )
    yield
    GRANTS.clear()
    GRANTS.update(saved)


@pytest.fixture
def bookmarks(client: TestClient, mocks: Mocks) -> AsyncMock:
    repo = create_autospec(IBookmarkRepository, instance=True)
    repo.find_by_user_id_and_job_id.return_value = None
    mocks.jobs.find_by_id.return_value = object()  # the job exists
    client.app.state.container.override(IBookmarkRepository, repo)  # type: ignore[attr-defined]
    return repo


def candidate() -> dict[str, str]:
    return bearer("candidate-1", UserRole.CANDIDATE)


# ─── Toggle ──────────────────────────────────────────────


def test_toggle_on_returns_201(client: TestClient, bookmarks: AsyncMock) -> None:
    response = client.post(f"{BASE}/toggle/job-1", headers=candidate())
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Job bookmarked"
    assert body["data"] == {"bookmarked": True}
    saved = bookmarks.save.await_args.args[0]
    assert (saved.user_id, saved.job_id) == ("candidate-1", "job-1")


def test_toggle_off(client: TestClient, bookmarks: AsyncMock) -> None:
    bookmarks.find_by_user_id_and_job_id.return_value = Bookmark(
        user_id="candidate-1", job_id="job-1"
    )
    response = client.post(f"{BASE}/toggle/job-1", headers=candidate())
    assert response.status_code == 201
    assert response.json()["message"] == "Bookmark removed"
    assert response.json()["data"] == {"bookmarked": False}
    bookmarks.delete.assert_awaited_once_with("candidate-1", "job-1")


def test_toggle_a_missing_job_is_404(
    client: TestClient, bookmarks: AsyncMock, mocks: Mocks
) -> None:
    mocks.jobs.find_by_id.return_value = None
    response = client.post(f"{BASE}/toggle/job-1", headers=candidate())
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "BOOKMARK_JOB_NOT_FOUND"
    assert body["message"] == 'Job with id "job-1" not found'


def test_a_concurrent_double_toggle_is_409(client: TestClient, bookmarks: AsyncMock) -> None:
    orig = SimpleNamespace(sqlstate="23505", constraint_name="bookmarks_userId_jobId_key")
    bookmarks.save.side_effect = IntegrityError("INSERT INTO bookmarks ...", {}, orig)  # type: ignore[arg-type]
    response = client.post(f"{BASE}/toggle/job-1", headers=candidate())
    assert response.status_code == 409
    assert response.json()["code"] == "DUPLICATE_ENTITY"


def test_recruiter_cannot_toggle(client: TestClient, bookmarks: AsyncMock) -> None:
    response = client.post(
        f"{BASE}/toggle/job-1", headers=bearer("recruiter-1", UserRole.RECRUITER)
    )
    assert response.status_code == 403


def test_toggle_requires_authentication(client: TestClient, bookmarks: AsyncMock) -> None:
    assert client.post(f"{BASE}/toggle/job-1").status_code == 401


# ─── List ────────────────────────────────────────────────


def test_list_with_pagination_metadata(client: TestClient, bookmarks: AsyncMock) -> None:
    bookmarks.find_all_by_user_id.return_value = PaginatedBookmarks(
        bookmarks=[
            Bookmark(
                id="bm-1",
                user_id="candidate-1",
                job_id="job-1",
                created_at=datetime(2026, 1, 1),
            )
        ],
        total=11,
    )
    response = client.get(f"{BASE}?page=2&limit=5", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Bookmarks retrieved successfully"
    assert body["metadata"] == {"total": 11, "page": 2, "limit": 5}
    assert list(body["data"][0]) == ["id", "userId", "jobId", "createdAt"]
    assert body["data"][0]["createdAt"] == "2026-01-01T00:00:00.000Z"
    bookmarks.find_all_by_user_id.assert_awaited_once_with("candidate-1", skip=5, take=5)


def test_list_defaults_to_page_1_limit_10(client: TestClient, bookmarks: AsyncMock) -> None:
    bookmarks.find_all_by_user_id.return_value = PaginatedBookmarks(bookmarks=[], total=0)
    response = client.get(BASE, headers=candidate())
    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["metadata"] == {"total": 0, "page": 1, "limit": 10}


def test_list_rejects_a_limit_over_50(client: TestClient, bookmarks: AsyncMock) -> None:
    response = client.get(f"{BASE}?limit=51", headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_recruiter_cannot_list(client: TestClient, bookmarks: AsyncMock) -> None:
    response = client.get(BASE, headers=bearer("recruiter-1", UserRole.RECRUITER))
    assert response.status_code == 403
