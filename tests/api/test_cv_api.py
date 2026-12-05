"""HTTP contract of /cvs, including the multipart upload."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.config.settings import Settings
from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.domain.value_objects.cv_file_type import CvFileType

from .conftest import GRANTS, SETTINGS, Mocks, bearer

BASE = "/api/v1/cvs"
PDF = b"%PDF-1.7 fake"
MAX = 64  # a tiny CV_MAX_FILE_SIZE so the size limits are cheap to hit


@pytest.fixture(autouse=True)
def cv_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.CANDIDATE] = frozenset(
        p.value
        for p in (
            Permission.CV_CREATE,
            Permission.CV_READ_OWN,
            Permission.CV_UPDATE_OWN,
            Permission.CV_DELETE_OWN,
        )
    )
    yield
    GRANTS.clear()
    GRANTS.update(saved)


def make_cv(**overrides: Any) -> Cv:
    fields: dict[str, Any] = {
        "id": "cv-1",
        "title": "Backend CV",
        "original_name": "me.pdf",
        "file_type": CvFileType.PDF,
        "mime_type": "application/pdf",
        "file_size": len(PDF),
        "file_key": "cvs/candidate-1/2026/01/cv-1.pdf",
        "user_id": "candidate-1",
        "created_at": datetime(2026, 1, 1),
        "updated_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return Cv(**fields)


@pytest.fixture
def cvs(client: TestClient, mocks: Mocks) -> AsyncMock:
    repo = create_autospec(ICvRepository, instance=True)

    async def save(cv: Cv) -> Cv:
        cv.created_at = cv.updated_at = datetime(2026, 1, 1)
        return cv

    async def echo(cv: Cv) -> Cv:
        return cv

    repo.save.side_effect = save
    repo.update.side_effect = echo
    repo.find_by_id.return_value = make_cv()
    repo.has_recruiter_access.return_value = False
    repo.has_active_application_reference.return_value = False
    mocks.storage.get_signed_url.return_value = "https://signed.example/cv"

    container = client.app.state.container  # type: ignore[attr-defined]
    container.override(ICvRepository, repo)
    container.override(Settings, SETTINGS.model_copy(update={"cv_max_file_size": MAX}))
    return repo


def candidate(user_id: str = "candidate-1") -> dict[str, str]:
    return bearer(user_id, UserRole.CANDIDATE)


def post_cv(client: TestClient, *, data: Any = None, files: Any = None) -> Any:
    if files is None:
        files = {"file": ("me.pdf", PDF, "application/pdf")}
    return client.post(
        BASE,
        data={"title": "Backend CV"} if data is None else data,
        files=files,
        headers=candidate(),
    )


# ─── Upload ──────────────────────────────────────────────


def test_upload_returns_201(client: TestClient, cvs: AsyncMock, mocks: Mocks) -> None:
    response = post_cv(client)
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "CV uploaded successfully"
    data = body["data"]
    assert list(data) == [
        "id",
        "title",
        "originalName",
        "fileType",
        "mimeType",
        "fileSize",
        "status",
        "createdAt",
        "updatedAt",
        "userId",
    ]
    assert (data["title"], data["fileType"], data["fileSize"], data["status"]) == (
        "Backend CV",
        "PDF",
        len(PDF),
        "PUBLISHED",
    )
    params = mocks.storage.upload_buffer.await_args.args[0]
    assert params.content == PDF
    assert params.key.startswith("cvs/candidate-1/")


def test_upload_without_a_file(client: TestClient, cvs: AsyncMock) -> None:
    response = client.post(BASE, data={"title": "Backend CV"}, headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "CV_FILE_REQUIRED"


def test_upload_validates_the_title_first(client: TestClient, cvs: AsyncMock) -> None:
    response = post_cv(client, data={})
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == (
        "title must be shorter than or equal to 300 characters, "
        "title should not be empty, title must be a string"
    )
    cvs.save.assert_not_called()


def test_upload_rejects_unknown_fields(client: TestClient, cvs: AsyncMock) -> None:
    response = post_cv(client, data={"title": "t", "userId": "someone-else"})
    assert response.status_code == 400
    assert response.json()["message"] == "property userId should not exist"


def test_upload_rejects_a_file_under_another_field_name(client: TestClient, cvs: AsyncMock) -> None:
    response = post_cv(client, files={"cv": ("me.pdf", PDF, "application/pdf")})
    assert response.status_code == 400
    assert response.json()["message"] == "Unexpected field"


def test_a_file_far_over_the_limit_is_413(client: TestClient, cvs: AsyncMock, mocks: Mocks) -> None:
    big = PDF + b"x" * (MAX + 2048)
    response = post_cv(client, files={"file": ("me.pdf", big, "application/pdf")})
    assert response.status_code == 413
    assert response.json()["message"] == "File too large"
    mocks.storage.upload_buffer.assert_not_called()


def test_a_file_just_over_the_limit_gets_the_domain_error(
    client: TestClient, cvs: AsyncMock
) -> None:
    just_over = PDF + b"x" * (MAX + 1 - len(PDF))
    response = post_cv(client, files={"file": ("me.pdf", just_over, "application/pdf")})
    assert response.status_code == 400
    assert response.json()["code"] == "CV_FILE_TOO_LARGE"


def test_a_spoofed_content_type_is_refused(client: TestClient, cvs: AsyncMock) -> None:
    response = post_cv(client, files={"file": ("me.pdf", b"MZ\x90\x00", "application/pdf")})
    assert response.status_code == 400
    assert response.json()["code"] == "CV_INVALID_FILE_TYPE"


def test_recruiter_cannot_upload(client: TestClient, cvs: AsyncMock) -> None:
    response = client.post(
        BASE,
        data={"title": "t"},
        files={"file": ("me.pdf", PDF, "application/pdf")},
        headers=bearer("recruiter-1", UserRole.RECRUITER),
    )
    assert response.status_code == 403


def test_upload_requires_authentication(client: TestClient, cvs: AsyncMock) -> None:
    assert client.post(BASE, data={"title": "t"}).status_code == 401


# ─── Read ────────────────────────────────────────────────


def test_list_my_cvs(client: TestClient, cvs: AsyncMock) -> None:
    cvs.find_all_by_user_id.return_value = [make_cv()]
    response = client.get(BASE, headers=candidate())
    assert response.status_code == 200
    assert response.json()["message"] == "CVs retrieved successfully"
    assert [c["id"] for c in response.json()["data"]] == ["cv-1"]


def test_get_by_the_owner(client: TestClient, cvs: AsyncMock) -> None:
    response = client.get(f"{BASE}/cv-1", headers=candidate())
    assert response.status_code == 200
    assert response.json()["message"] == "CV retrieved successfully"


def test_get_needs_no_permission_but_an_access_chain(client: TestClient, cvs: AsyncMock) -> None:
    # A recruiter has no cv:* permission: the route only checks the access chain.
    response = client.get(f"{BASE}/cv-1", headers=bearer("recruiter-1", UserRole.RECRUITER))
    assert response.status_code == 403
    assert response.json()["code"] == "CV_DOWNLOAD_ACCESS_DENIED"
    cvs.has_recruiter_access.return_value = True
    ok = client.get(f"{BASE}/cv-1", headers=bearer("recruiter-1", UserRole.RECRUITER))
    assert ok.status_code == 200


def test_download(client: TestClient, cvs: AsyncMock) -> None:
    response = client.get(f"{BASE}/cv-1/download", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Download URL generated successfully"
    assert list(body["data"]) == ["url", "expiresAt"]
    assert body["data"]["url"] == "https://signed.example/cv"


def test_get_missing_cv_is_404(client: TestClient, cvs: AsyncMock) -> None:
    cvs.find_by_id.return_value = None
    response = client.get(f"{BASE}/cv-1", headers=candidate())
    assert response.status_code == 404
    assert response.json()["message"] == 'CV with id "cv-1" not found'


# ─── Write ───────────────────────────────────────────────


def test_update_title(client: TestClient, cvs: AsyncMock) -> None:
    response = client.patch(f"{BASE}/cv-1", json={"title": " New "}, headers=candidate())
    assert response.status_code == 200
    assert response.json()["message"] == "CV updated successfully"
    assert response.json()["data"]["title"] == "New"


def test_update_title_too_long(client: TestClient, cvs: AsyncMock) -> None:
    response = client.patch(f"{BASE}/cv-1", json={"title": "x" * 301}, headers=candidate())
    assert response.status_code == 400
    assert response.json()["message"] == "title must be shorter than or equal to 300 characters"


def test_update_with_an_empty_title(client: TestClient, cvs: AsyncMock) -> None:
    response = client.patch(f"{BASE}/cv-1", json={"title": ""}, headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "CV_TITLE_REQUIRED"


def test_update_someone_elses_cv(client: TestClient, cvs: AsyncMock) -> None:
    response = client.patch(f"{BASE}/cv-1", json={"title": "x"}, headers=candidate("candidate-2"))
    assert response.status_code == 403
    assert response.json()["code"] == "CV_NOT_OWNER"


def test_publish_an_already_published_cv(client: TestClient, cvs: AsyncMock) -> None:
    response = client.patch(f"{BASE}/cv-1/publish", headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "CV_ALREADY_PUBLISHED"


def test_delete_returns_204(client: TestClient, cvs: AsyncMock) -> None:
    response = client.delete(f"{BASE}/cv-1", headers=candidate())
    assert response.status_code == 204
    assert response.content == b""
    assert cvs.update.await_args.args[0].is_deleted


def test_delete_while_an_application_is_active(client: TestClient, cvs: AsyncMock) -> None:
    cvs.has_active_application_reference.return_value = True
    response = client.delete(f"{BASE}/cv-1", headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "CV_REFERENCED_BY_ACTIVE_APPLICATION"
