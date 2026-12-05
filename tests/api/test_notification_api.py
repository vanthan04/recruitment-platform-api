"""HTTP contract of /notifications."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.enums.user_role import UserRole
from app.modules.notification.domain.entities.notification import Notification
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
    PaginatedNotifications,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType

from .conftest import bearer

BASE = "/api/v1/notifications"


def make_notification(**overrides: Any) -> Notification:
    fields: dict[str, Any] = {
        "id": "n-1",
        "user_id": "candidate-1",
        "type": NotificationType.APPLICATION_STATUS_CHANGED,
        "title": "Đơn ứng tuyển được cập nhật",
        "message": "M",
        "metadata": {"applicationId": "app-1", "jobId": "job-1", "status": "HIRED"},
        "created_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return Notification(**fields)


@pytest.fixture
def notifications(client: TestClient) -> AsyncMock:
    repo = create_autospec(INotificationRepository, instance=True)

    async def echo(n: Notification) -> Notification:
        return n

    repo.update.side_effect = echo
    repo.find_by_id.return_value = make_notification()
    client.app.state.container.override(INotificationRepository, repo)  # type: ignore[attr-defined]
    return repo


def candidate() -> dict[str, str]:
    # No notification permission exists: any signed-in user (even one with no grants) may use it.
    return bearer("candidate-1", UserRole.CANDIDATE)


def test_list(client: TestClient, notifications: AsyncMock) -> None:
    notifications.find_all_by_user_paginated.return_value = PaginatedNotifications(
        notifications=[make_notification()], total=3
    )
    response = client.get(f"{BASE}?page=2&limit=1", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Notifications retrieved successfully"
    assert body["metadata"] == {"total": 3, "page": 2, "limit": 1}
    item = body["data"][0]
    assert list(item) == ["id", "type", "title", "message", "readAt", "metadata", "createdAt"]
    assert item["type"] == "APPLICATION_STATUS_CHANGED"
    assert item["readAt"] is None
    # metadata keys are passed through as stored, not re-cased.
    assert item["metadata"] == {"applicationId": "app-1", "jobId": "job-1", "status": "HIRED"}
    assert item["createdAt"] == "2026-01-01T00:00:00.000Z"
    notifications.find_all_by_user_paginated.assert_awaited_once_with("candidate-1", 2, 1)


def test_list_defaults(client: TestClient, notifications: AsyncMock) -> None:
    notifications.find_all_by_user_paginated.return_value = PaginatedNotifications(
        notifications=[], total=0
    )
    response = client.get(BASE, headers=candidate())
    assert response.status_code == 200
    assert response.json()["metadata"] == {"total": 0, "page": 1, "limit": 10}


def test_list_rejects_an_invalid_page(client: TestClient, notifications: AsyncMock) -> None:
    response = client.get(f"{BASE}?page=0", headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_list_requires_authentication(client: TestClient, notifications: AsyncMock) -> None:
    assert client.get(BASE).status_code == 401


def test_mark_as_read(client: TestClient, notifications: AsyncMock) -> None:
    response = client.patch(f"{BASE}/n-1/read", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Notification marked as read"
    assert body["data"]["id"] == "n-1"
    assert body["data"]["readAt"] is not None


def test_mark_as_read_twice(client: TestClient, notifications: AsyncMock) -> None:
    notifications.find_by_id.return_value = make_notification(read_at=datetime(2026, 1, 2))
    response = client.patch(f"{BASE}/n-1/read", headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "NOTIFICATION_ALREADY_READ"


def test_mark_someone_elses_notification(client: TestClient, notifications: AsyncMock) -> None:
    notifications.find_by_id.return_value = make_notification(user_id="candidate-2")
    response = client.patch(f"{BASE}/n-1/read", headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "NOTIFICATION_NOT_FOUND"


def test_mark_all_as_read(client: TestClient, notifications: AsyncMock) -> None:
    response = client.patch(f"{BASE}/read-all", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "All notifications marked as read"
    assert body["data"] is None
    notifications.mark_all_as_read.assert_awaited_once_with("candidate-1")


def test_recruiter_can_use_notifications_too(client: TestClient, notifications: AsyncMock) -> None:
    response = client.patch(f"{BASE}/read-all", headers=bearer("recruiter-1"))
    assert response.status_code == 200
    notifications.mark_all_as_read.assert_awaited_once_with("recruiter-1")
