"""HTTP contract of /categories and /skills."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.enums.user_role import UserRole
from app.modules.category.domain.entities.category import Category
from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.skill.domain.entities.skill import Skill
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository

from .conftest import GRANTS, bearer

ITEM_ID = "33333333-3333-4333-8333-333333333333"

# (path, entity, repository port, singular label, name max length, plural label)
KINDS = {
    "categories": (
        "/api/v1/categories",
        Category,
        ICategoryRepository,
        "Category",
        200,
        "Categories",
    ),
    "skills": ("/api/v1/skills", Skill, ISkillRepository, "Skill", 100, "Skills"),
}


@pytest.fixture(autouse=True)
def admin_grants() -> Iterator[None]:
    granted = frozenset(
        f"{kind}:{action}"
        for kind in ("category", "skill")
        for action in ("create", "update", "delete")
    )
    GRANTS[UserRole.ADMIN] = granted
    yield
    GRANTS.pop(UserRole.ADMIN, None)


@pytest.fixture(params=list(KINDS))
def kind(request: pytest.FixtureRequest) -> tuple[Any, ...]:
    return KINDS[request.param]


@pytest.fixture
def repo(client: TestClient, kind: tuple[Any, ...]) -> AsyncMock:
    mock = create_autospec(kind[2], instance=True)
    mock.exists_by_slug.return_value = False
    mock.count_referencing_jobs.return_value = 0

    async def echo(item: Any) -> Any:
        return item

    mock.save.side_effect = echo
    mock.update.side_effect = echo
    client.app.state.container.override(kind[2], mock)  # type: ignore[attr-defined]
    return mock


def admin() -> dict[str, str]:
    return bearer("admin-1", UserRole.ADMIN)


def make(kind: tuple[Any, ...], **overrides: Any) -> Any:
    fields = {
        "id": ITEM_ID,
        "name": "TypeScript",
        "slug": "typescript",
        "created_at": datetime(2026, 1, 1),
        "updated_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return kind[1](**fields)


def test_list_is_public(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    repo.find_all.return_value = [make(kind)]
    response = client.get(kind[0])
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == f"{kind[5]} retrieved successfully"
    assert list(body["data"][0]) == ["id", "name", "slug", "createdAt", "updatedAt"]


def test_admin_creates_with_201(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    response = client.post(kind[0], json={"name": "Type Script"}, headers=admin())
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == f"{kind[3]} created successfully"
    assert body["data"]["slug"] == "type-script"


def test_recruiter_cannot_create(
    client: TestClient, kind: tuple[Any, ...], repo: AsyncMock
) -> None:
    response = client.post(kind[0], json={"name": "X"}, headers=bearer("r-1", UserRole.RECRUITER))
    assert response.status_code == 403


def test_name_validation(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    max_len = kind[4]
    response = client.post(kind[0], json={"name": "x" * (max_len + 1)}, headers=admin())
    assert response.status_code == 400
    assert response.json()["message"] == (
        f"name must be shorter than or equal to {max_len} characters"
    )
    missing = client.post(kind[0], json={}, headers=admin())
    assert missing.json()["message"] == (
        f"name must be shorter than or equal to {max_len} characters, "
        "name should not be empty, name must be a string"
    )


def test_update_keeps_the_slug(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    repo.find_by_id.return_value = make(kind)
    response = client.patch(f"{kind[0]}/{ITEM_ID}", json={"name": "TS"}, headers=admin())
    assert response.status_code == 200
    assert (response.json()["data"]["name"], response.json()["data"]["slug"]) == (
        "TS",
        "typescript",
    )


def test_delete_in_use_is_400(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    repo.find_by_id.return_value = make(kind)
    repo.count_referencing_jobs.return_value = 2
    response = client.delete(f"{kind[0]}/{ITEM_ID}", headers=admin())
    assert response.status_code == 400
    assert response.json()["code"] == f"{kind[3].upper()}_IN_USE"


def test_delete_missing_is_404(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    repo.find_by_id.return_value = None
    response = client.delete(f"{kind[0]}/{ITEM_ID}", headers=admin())
    assert response.status_code == 404
    assert response.json()["code"] == f"{kind[3].upper()}_NOT_FOUND"


def test_delete_returns_204(client: TestClient, kind: tuple[Any, ...], repo: AsyncMock) -> None:
    repo.find_by_id.return_value = make(kind)
    response = client.delete(f"{kind[0]}/{ITEM_ID}", headers=admin())
    assert response.status_code == 204
    assert response.content == b""
    repo.delete.assert_awaited_once_with(ITEM_ID)
