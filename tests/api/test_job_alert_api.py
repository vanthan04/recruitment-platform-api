"""HTTP contract of /saved-searches."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.modules.job_alert.application.ports.category_lookup_port import (
    IJobAlertCategoryLookupPort,
)
from app.modules.job_alert.domain.entities.saved_search import SavedSearch
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
    PaginatedSavedSearches,
)

from .conftest import GRANTS, bearer

BASE = "/api/v1/saved-searches"


@pytest.fixture(autouse=True)
def saved_search_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.CANDIDATE] = frozenset(
        p.value
        for p in (
            Permission.SAVED_SEARCH_CREATE,
            Permission.SAVED_SEARCH_READ,
            Permission.SAVED_SEARCH_DELETE,
        )
    )
    yield
    GRANTS.clear()
    GRANTS.update(saved)


@pytest.fixture
def repo(client: TestClient) -> AsyncMock:
    r = create_autospec(ISavedSearchRepository, instance=True)
    r.count_by_user_id.return_value = 0

    async def save(s: SavedSearch) -> SavedSearch:
        s.created_at = datetime(2026, 1, 1)
        return s

    r.save.side_effect = save
    client.app.state.container.override(ISavedSearchRepository, r)  # type: ignore[attr-defined]
    return r


@pytest.fixture
def categories(client: TestClient) -> AsyncMock:
    port = create_autospec(IJobAlertCategoryLookupPort, instance=True)
    port.exists.return_value = True
    client.app.state.container.override(IJobAlertCategoryLookupPort, port)  # type: ignore[attr-defined]
    return port


def candidate() -> dict[str, str]:
    return bearer("candidate-1", UserRole.CANDIDATE)


def test_create(client: TestClient, repo: AsyncMock, categories: AsyncMock) -> None:
    response = client.post(
        BASE,
        json={"keyword": "Node.js", "categoryId": "cat-1", "workMode": "REMOTE"},
        headers=candidate(),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Saved search created successfully"
    data = body["data"]
    assert list(data) == [
        "id",
        "keyword",
        "location",
        "categoryId",
        "employmentType",
        "workMode",
        "createdAt",
    ]
    assert data["keyword"] == "Node.js"
    assert data["location"] is None
    assert data["workMode"] == "REMOTE"
    assert data["employmentType"] is None
    assert data["createdAt"] == "2026-01-01T00:00:00.000Z"
    categories.exists.assert_awaited_once_with("cat-1")
    assert repo.save.await_args.args[0].user_id == "candidate-1"


def test_create_with_an_unknown_category(
    client: TestClient, repo: AsyncMock, categories: AsyncMock
) -> None:
    categories.exists.return_value = False
    response = client.post(BASE, json={"categoryId": "cat-1"}, headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "JOB_ALERT_CATEGORY_NOT_FOUND"


def test_create_over_the_limit(client: TestClient, repo: AsyncMock, categories: AsyncMock) -> None:
    repo.count_by_user_id.return_value = 20
    response = client.post(BASE, json={}, headers=candidate())
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "JOB_ALERT_SAVED_SEARCH_LIMIT_REACHED"
    assert body["message"] == (
        "You can save up to 20 searches — delete one before creating another"
    )


def test_create_validates_the_enums(
    client: TestClient, repo: AsyncMock, categories: AsyncMock
) -> None:
    response = client.post(BASE, json={"employmentType": "FREELANCE"}, headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_recruiter_cannot_create(
    client: TestClient, repo: AsyncMock, categories: AsyncMock
) -> None:
    response = client.post(BASE, json={}, headers=bearer("recruiter-1"))
    assert response.status_code == 403


def test_list(client: TestClient, repo: AsyncMock) -> None:
    repo.find_all_by_user_id.return_value = PaginatedSavedSearches(
        saved_searches=[
            SavedSearch(
                id="ss-1", user_id="candidate-1", keyword="go", created_at=datetime(2026, 1, 1)
            )
        ],
        total=3,
    )

    response = client.get(f"{BASE}?page=2&limit=1", headers=candidate())

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Saved searches retrieved successfully"
    assert body["metadata"] == {"total": 3, "page": 2, "limit": 1}
    assert body["data"][0]["keyword"] == "go"
    repo.find_all_by_user_id.assert_awaited_once_with("candidate-1", skip=1, take=1)


def test_list_requires_authentication(client: TestClient, repo: AsyncMock) -> None:
    assert client.get(BASE).status_code == 401


def test_delete_returns_204_without_a_body(client: TestClient, repo: AsyncMock) -> None:
    repo.find_by_id.return_value = SavedSearch(id="ss-1", user_id="candidate-1")
    response = client.delete(f"{BASE}/ss-1", headers=candidate())
    assert response.status_code == 204
    assert response.content == b""
    repo.delete.assert_awaited_once_with("ss-1")


def test_delete_someone_elses(client: TestClient, repo: AsyncMock) -> None:
    repo.find_by_id.return_value = SavedSearch(id="ss-1", user_id="candidate-2")
    response = client.delete(f"{BASE}/ss-1", headers=candidate())
    assert response.status_code == 403
    assert response.json()["code"] == "JOB_ALERT_NOT_OWNER"


def test_delete_missing(client: TestClient, repo: AsyncMock) -> None:
    repo.find_by_id.return_value = None
    response = client.delete(f"{BASE}/ss-1", headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "JOB_ALERT_SAVED_SEARCH_NOT_FOUND"
