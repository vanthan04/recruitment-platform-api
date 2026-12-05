"""HTTP contract of /job-applications."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.modules.application.application.ports.cv_lookup_port import (
    CvLookupResult,
    ICvLookupPort,
)
from app.modules.application.application.ports.job_lookup_port import (
    IJobLookupPort,
    JobLookupResult,
)
from app.modules.application.application.ports.user_lookup_port import (
    ApplicationUserLookupResult,
    IApplicationUserLookupPort,
)
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.repositories.application_annotation_repository import (
    ApplicationNoteRecord,
    CreateApplicationNoteInput,
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    IApplicationStatusHistoryRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
    PaginatedApplications,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus

from .conftest import GRANTS, bearer

BASE = "/api/v1/job-applications"
JOB_ID = "11111111-1111-4111-8111-111111111111"
CV_ID = "22222222-2222-4222-8222-222222222222"
APP_ID = "app-1"


@pytest.fixture(autouse=True)
def application_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.CANDIDATE] = frozenset(
        p.value
        for p in (
            Permission.APPLICATION_CREATE,
            Permission.APPLICATION_READ_OWN,
            Permission.APPLICATION_WITHDRAW_OWN,
        )
    )
    GRANTS[UserRole.RECRUITER] = saved[UserRole.RECRUITER] | frozenset(
        p.value
        for p in (
            Permission.APPLICATION_READ,
            Permission.APPLICATION_READ_OWN,
            Permission.APPLICATION_UPDATE,
        )
    )
    yield
    GRANTS.clear()
    GRANTS.update(saved)


@dataclass
class Ports:
    applications: AsyncMock
    history: AsyncMock
    annotations: AsyncMock
    jobs: AsyncMock
    cvs: AsyncMock
    users: AsyncMock


def make_application(**overrides: Any) -> JobApplication:
    fields: dict[str, Any] = {
        "id": APP_ID,
        "user_id": "candidate-1",
        "job_id": JOB_ID,
        "cv_id": CV_ID,
        "created_at": datetime(2026, 1, 1),
        "updated_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return JobApplication(**fields)


@pytest.fixture
def ports(client: TestClient) -> Ports:
    p = Ports(
        applications=create_autospec(IJobApplicationRepository, instance=True),
        history=create_autospec(IApplicationStatusHistoryRepository, instance=True),
        annotations=create_autospec(IApplicationAnnotationRepository, instance=True),
        jobs=create_autospec(IJobLookupPort, instance=True),
        cvs=create_autospec(ICvLookupPort, instance=True),
        users=create_autospec(IApplicationUserLookupPort, instance=True),
    )
    p.jobs.find_by_id.return_value = JobLookupResult(
        id=JOB_ID,
        title="Backend Developer",
        posted_by_id="recruiter-1",
        is_open=True,
        is_expired=False,
        is_deleted=False,
        view_count=7,
    )
    p.cvs.find_by_id.return_value = CvLookupResult(
        id=CV_ID, user_id="candidate-1", is_published=True, is_deleted=False
    )
    p.applications.find_by_user_id_and_job_id.return_value = None
    p.applications.find_by_id.return_value = make_application()

    async def save(app: JobApplication) -> JobApplication:
        app.id = APP_ID
        app.created_at = app.updated_at = datetime(2026, 1, 1)
        return app

    async def update_with_history(app: JobApplication, _history: Any) -> JobApplication:
        return app

    async def create_note(input: CreateApplicationNoteInput) -> ApplicationNoteRecord:
        return ApplicationNoteRecord(
            id="note-1",
            application_id=input.application_id,
            author_id=input.author_id,
            content=input.content,
            created_at=datetime(2026, 1, 2),
        )

    p.applications.save.side_effect = save
    p.applications.update_with_status_history.side_effect = update_with_history
    p.annotations.create_note.side_effect = create_note
    p.annotations.find_starred_application_ids.return_value = set()
    p.users.find_many_by_ids.return_value = {}

    container = client.app.state.container  # type: ignore[attr-defined]
    container.override(IJobApplicationRepository, p.applications)
    container.override(IApplicationStatusHistoryRepository, p.history)
    container.override(IApplicationAnnotationRepository, p.annotations)
    container.override(IJobLookupPort, p.jobs)
    container.override(ICvLookupPort, p.cvs)
    container.override(IApplicationUserLookupPort, p.users)
    return p


def candidate() -> dict[str, str]:
    return bearer("candidate-1", UserRole.CANDIDATE)


def recruiter(user_id: str = "recruiter-1") -> dict[str, str]:
    return bearer(user_id, UserRole.RECRUITER)


# ─── Apply ───────────────────────────────────────────────


def test_apply_returns_201_with_the_application(client: TestClient, ports: Ports) -> None:
    response = client.post(
        BASE, json={"jobId": JOB_ID, "cvId": CV_ID, "coverLetter": "Hi"}, headers=candidate()
    )
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Application submitted successfully"
    assert body["data"] == {
        "id": APP_ID,
        "status": "APPLIED",
        "coverLetter": "Hi",
        "userId": "candidate-1",
        "jobId": JOB_ID,
        "cvId": CV_ID,
        "createdAt": "2026-01-01T00:00:00.000Z",
        "updatedAt": "2026-01-01T00:00:00.000Z",
    }


def test_apply_requires_authentication(client: TestClient, ports: Ports) -> None:
    assert client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}).status_code == 401


def test_recruiter_cannot_apply(client: TestClient, ports: Ports) -> None:
    response = client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}, headers=recruiter())
    assert response.status_code == 403


def test_apply_validation_messages(client: TestClient, ports: Ports) -> None:
    response = client.post(
        BASE, json={"jobId": "not-a-uuid", "coverLetter": "x" * 2001}, headers=candidate()
    )
    assert response.status_code == 400
    message = response.json()["message"]
    assert "jobId must be a UUID" in message
    assert "cvId should not be empty, cvId must be a UUID" in message
    assert "coverLetter must be shorter than or equal to 2000 characters" in message


def test_apply_rejects_unknown_properties(client: TestClient, ports: Ports) -> None:
    response = client.post(
        BASE, json={"jobId": JOB_ID, "cvId": CV_ID, "status": "HIRED"}, headers=candidate()
    )
    assert response.status_code == 400


def test_apply_twice_is_409(client: TestClient, ports: Ports) -> None:
    ports.applications.find_by_user_id_and_job_id.return_value = make_application()
    response = client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}, headers=candidate())
    assert response.status_code == 409
    assert response.json()["code"] == "APPLICATION_ALREADY_APPLIED"


def test_apply_to_a_closed_job_is_400(client: TestClient, ports: Ports) -> None:
    ports.jobs.find_by_id.return_value = JobLookupResult(
        id=JOB_ID,
        title="t",
        posted_by_id="recruiter-1",
        is_open=False,
        is_expired=False,
        is_deleted=False,
        view_count=0,
    )
    response = client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}, headers=candidate())
    assert response.status_code == 400
    assert response.json()["code"] == "APPLICATION_JOB_NOT_ACCEPTING"


def test_apply_with_someone_elses_cv_is_403(client: TestClient, ports: Ports) -> None:
    ports.cvs.find_by_id.return_value = CvLookupResult(
        id=CV_ID, user_id="other", is_published=True, is_deleted=False
    )
    response = client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}, headers=candidate())
    assert response.status_code == 403
    assert response.json()["code"] == "APPLICATION_CV_NOT_OWNER"


def test_apply_with_a_missing_cv_is_404(client: TestClient, ports: Ports) -> None:
    ports.cvs.find_by_id.return_value = None
    response = client.post(BASE, json={"jobId": JOB_ID, "cvId": CV_ID}, headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "APPLICATION_CV_NOT_FOUND"


# ─── Lists and stats ─────────────────────────────────────


def test_my_applications_with_page_metadata(client: TestClient, ports: Ports) -> None:
    ports.applications.find_all_by_user_id.return_value = PaginatedApplications(
        [make_application()], 1
    )
    response = client.get(f"{BASE}/my-applications?page=1&limit=5", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Applications retrieved successfully"
    assert body["metadata"] == {"total": 1, "page": 1, "limit": 5}
    assert "isStarred" not in body["data"][0]
    assert "candidate" not in body["data"][0]


def test_list_by_job_shows_candidate_and_star(client: TestClient, ports: Ports) -> None:
    ports.applications.find_all_by_job_id.return_value = PaginatedApplications(
        [make_application()], 1
    )
    ports.users.find_many_by_ids.return_value = {
        "candidate-1": ApplicationUserLookupResult(
            id="candidate-1", full_name="An Nguyen", avatar_url=None
        )
    }
    ports.annotations.find_starred_application_ids.return_value = {APP_ID}
    response = client.get(f"{BASE}/job/{JOB_ID}", headers=recruiter())
    assert response.status_code == 200
    item = response.json()["data"][0]
    assert item["candidate"] == {"id": "candidate-1", "fullName": "An Nguyen", "avatarUrl": None}
    assert item["isStarred"] is True
    assert response.json()["metadata"] == {"total": 1, "page": 1, "limit": 10}


def test_list_by_job_for_someone_elses_job_is_403(client: TestClient, ports: Ports) -> None:
    response = client.get(f"{BASE}/job/{JOB_ID}", headers=recruiter("recruiter-2"))
    assert response.status_code == 403
    assert response.json()["code"] == "APPLICATION_LIST_ACCESS_DENIED"


def test_candidate_cannot_list_by_job(client: TestClient, ports: Ports) -> None:
    assert client.get(f"{BASE}/job/{JOB_ID}", headers=candidate()).status_code == 403


def test_job_stats(client: TestClient, ports: Ports) -> None:
    ports.applications.count_by_job_id_grouped_by_status.return_value = {"APPLIED": 2, "HIRED": 1}
    response = client.get(f"{BASE}/job/{JOB_ID}/stats", headers=recruiter())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Job stats retrieved successfully"
    assert body["data"]["totalApplications"] == 3
    assert body["data"]["viewCount"] == 7
    assert list(body["data"])[:3] == ["jobId", "viewCount", "totalApplications"]


def test_status_history_for_the_candidate(client: TestClient, ports: Ports) -> None:
    ports.history.find_by_application_id.return_value = []
    response = client.get(f"{BASE}/{APP_ID}/history", headers=candidate())
    assert response.status_code == 200
    assert response.json()["message"] == "Application status history retrieved successfully"


def test_status_history_for_a_stranger_is_403(client: TestClient, ports: Ports) -> None:
    response = client.get(f"{BASE}/{APP_ID}/history", headers=recruiter("recruiter-2"))
    assert response.status_code == 403
    assert response.json()["code"] == "APPLICATION_HISTORY_VIEW_NOT_ALLOWED"


# ─── Status changes ──────────────────────────────────────


def test_withdraw(client: TestClient, ports: Ports) -> None:
    response = client.patch(f"{BASE}/{APP_ID}/withdraw", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Application withdrawn successfully"
    assert body["data"]["status"] == "WITHDRAWN"


def test_withdraw_a_missing_application_is_404(client: TestClient, ports: Ports) -> None:
    ports.applications.find_by_id.return_value = None
    response = client.patch(f"{BASE}/{APP_ID}/withdraw", headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "APPLICATION_NOT_FOUND"
    assert response.json()["message"] == f'Application with id "{APP_ID}" not found'


def test_update_status(client: TestClient, ports: Ports) -> None:
    response = client.patch(
        f"{BASE}/{APP_ID}/status", json={"status": "SCREENING", "note": "ok"}, headers=recruiter()
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "SCREENING"


def test_update_status_skipping_a_stage_is_400(client: TestClient, ports: Ports) -> None:
    response = client.patch(
        f"{BASE}/{APP_ID}/status", json={"status": "HIRED"}, headers=recruiter()
    )
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "APPLICATION_INVALID_STATUS_TRANSITION"
    assert body["message"] == "Cannot transition application status from APPLIED to HIRED"


def test_update_status_validation(client: TestClient, ports: Ports) -> None:
    values = ", ".join(s.value for s in ApplicationStatus)
    response = client.patch(f"{BASE}/{APP_ID}/status", json={}, headers=recruiter())
    assert response.status_code == 400
    assert response.json()["message"] == (
        f"status should not be empty, status must be one of the following values: {values}"
    )
    bad = client.patch(f"{BASE}/{APP_ID}/status", json={"status": "DONE"}, headers=recruiter())
    assert bad.json()["message"] == f"status must be one of the following values: {values}"


# ─── Notes and star ──────────────────────────────────────


def test_add_note(client: TestClient, ports: Ports) -> None:
    response = client.post(
        f"{BASE}/{APP_ID}/notes", json={"content": " Good "}, headers=recruiter()
    )
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Note added successfully"
    assert body["data"] == {
        "id": "note-1",
        "content": "Good",
        "authorId": "recruiter-1",
        "createdAt": "2026-01-02T00:00:00.000Z",
    }


def test_note_validation(client: TestClient, ports: Ports) -> None:
    response = client.post(f"{BASE}/{APP_ID}/notes", json={"content": ""}, headers=recruiter())
    assert response.status_code == 400
    assert response.json()["message"] == "content should not be empty"


def test_candidate_cannot_read_notes(client: TestClient, ports: Ports) -> None:
    assert client.get(f"{BASE}/{APP_ID}/notes", headers=candidate()).status_code == 403


def test_list_notes(client: TestClient, ports: Ports) -> None:
    ports.annotations.find_notes.return_value = []
    response = client.get(f"{BASE}/{APP_ID}/notes", headers=recruiter())
    assert response.status_code == 200
    assert response.json()["message"] == "Application notes retrieved successfully"
    assert response.json()["data"] == []


def test_delete_note_returns_200_with_null_data(client: TestClient, ports: Ports) -> None:
    ports.annotations.find_note.return_value = ApplicationNoteRecord(
        id="note-1",
        application_id=APP_ID,
        author_id="recruiter-1",
        content="x",
        created_at=datetime(2026, 1, 2),
    )
    response = client.delete(f"{BASE}/{APP_ID}/notes/note-1", headers=recruiter())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Note deleted successfully"
    assert body["data"] is None
    ports.annotations.delete_note.assert_awaited_once_with("note-1")


def test_star(client: TestClient, ports: Ports) -> None:
    response = client.patch(f"{BASE}/{APP_ID}/star", json={"starred": True}, headers=recruiter())
    assert response.status_code == 200
    assert response.json()["message"] == "Star updated successfully"
    assert response.json()["data"] == {"isStarred": True}


@pytest.mark.parametrize("payload", [{}, {"starred": "true"}, {"starred": 1}])
def test_star_needs_a_real_boolean(
    client: TestClient, ports: Ports, payload: dict[str, Any]
) -> None:
    response = client.patch(f"{BASE}/{APP_ID}/star", json=payload, headers=recruiter())
    assert response.status_code == 400
    assert response.json()["message"] == "starred must be a boolean value"
