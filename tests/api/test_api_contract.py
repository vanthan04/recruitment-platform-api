"""The HTTP contract the frontend depends on: envelope, status codes, cookie,
error codes and validation messages."""

from __future__ import annotations

from datetime import datetime

from fastapi.testclient import TestClient

from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.security.passwords import hash_password_sync
from app.modules.auth.application.ports.auth_user_repository_port import AuthUserRecord
from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.repositories.job_repository import PaginatedJobs
from app.modules.job.domain.value_objects.job_status import JobStatus

from .conftest import Mocks, bearer

PASSWORD_HASH = hash_password_sync("Password123!")
ENVELOPE_KEYS = {"success", "message", "code", "data", "timestamp"}


def make_job(**overrides: object) -> Job:
    fields: dict[str, object] = {
        "id": "11111111-1111-4111-8111-111111111111",
        "title": "Backend Developer",
        "description": "Build things",
        "company_id": "company-1",
        "location": "Ho Chi Minh City",
        "posted_by_id": "recruiter-1",
        "status": JobStatus.OPEN,
        "created_at": datetime(2026, 1, 1),
        "updated_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return Job(**fields)  # type: ignore[arg-type]


async def _echo(job: Job, skill_ids: list[str] | None = None) -> Job:
    return job


class TestCommon:
    def test_unknown_route_is_a_nest_style_404(self, client: TestClient) -> None:
        response = client.get("/api/v1/does-not-exist")
        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False
        assert body["message"] == "Cannot GET /api/v1/does-not-exist"
        assert body["code"] == "HTTP_ERROR"
        assert body["metadata"]["requestId"]
        assert response.headers["x-request-id"] == body["metadata"]["requestId"]

    def test_healthcheck_without_a_database_is_a_masked_503(self, client: TestClient) -> None:
        response = client.get("/api/v1/healthcheck")
        assert response.status_code == 503
        assert response.json()["message"] == "Internal server error"

    def test_openapi_document_is_served(self, client: TestClient) -> None:
        response = client.get("/api/v1/docs-json")
        assert response.status_code == 200
        assert "/api/v1/jobs" in response.json()["paths"]


class TestAuth:
    def test_login_sets_the_access_token_cookie(self, client: TestClient, mocks: Mocks) -> None:
        mocks.users.find_by_email.return_value = AuthUserRecord(
            id="user-1",
            email="a@b.com",
            role=UserRole.CANDIDATE,
            status=UserStatus.ACTIVE,
            password=PASSWORD_HASH,
        )

        response = client.post(
            "/api/v1/auth/login", json={"email": "a@b.com", "password": "Password123!"}
        )

        assert response.status_code == 200
        body = response.json()
        assert ENVELOPE_KEYS <= set(body)
        assert body["success"] is True
        assert body["message"] == "Logged in successfully"
        assert set(body["data"]) == {"access_token", "refresh_token"}
        cookie = response.headers["set-cookie"]
        assert cookie.startswith(f"access_token={body['data']['access_token']};")
        assert "HttpOnly" in cookie
        assert "Max-Age=900" in cookie
        assert "SameSite=lax" in cookie
        mocks.refresh_tokens.create.assert_awaited_once()

    def test_wrong_password_is_401_with_the_auth_code(
        self, client: TestClient, mocks: Mocks
    ) -> None:
        mocks.users.find_by_email.return_value = None
        response = client.post(
            "/api/v1/auth/login", json={"email": "a@b.com", "password": "wrong-password"}
        )
        assert response.status_code == 401
        body = response.json()
        assert body["success"] is False
        assert body["code"] == "AUTH_INVALID_CREDENTIALS"
        assert "set-cookie" not in response.headers

    def test_validation_errors_use_the_class_validator_codes(self, client: TestClient) -> None:
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 400
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert body["message"] == (
            "EMAIL_IS_REQUIRED, EMAIL_IS_INVALID, PASSWORD_TOO_LONG, PASSWORD_IS_REQUIRED"
        )

    def test_unknown_body_fields_are_rejected(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "a@b.com", "password": "Password123!", "isAdmin": True},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "VALIDATION_ERROR"

    def test_protected_route_without_a_token_is_401(self, client: TestClient) -> None:
        response = client.post("/api/v1/auth/logout-all")
        assert response.status_code == 401
        assert response.json()["message"] == "Unauthorized"

    def test_auth_routes_are_throttled(self, client: TestClient, mocks: Mocks) -> None:
        mocks.users.find_by_email.return_value = None
        statuses = [
            client.post(
                "/api/v1/auth/login", json={"email": "a@b.com", "password": "wrong-password"}
            ).status_code
            for _ in range(6)
        ]
        assert statuses[:5] == [401] * 5
        assert statuses[5] == 429


class TestJobs:
    def test_public_list_returns_pagination_metadata(
        self, client: TestClient, mocks: Mocks
    ) -> None:
        mocks.jobs.find_all_paginated.return_value = PaginatedJobs(jobs=[make_job()], total=1)

        response = client.get("/api/v1/jobs?page=1&limit=10")

        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "Jobs retrieved successfully"
        assert body["metadata"] == {"total": 1, "page": 1, "limit": 10}
        job = body["data"][0]
        assert job["id"] == "11111111-1111-4111-8111-111111111111"
        assert job["status"] == "OPEN"
        assert "companyId" in job and "postedById" in job

    def test_create_requires_authentication(self, client: TestClient) -> None:
        response = client.post("/api/v1/jobs", json={})
        assert response.status_code == 401

    def test_candidate_cannot_create_a_job(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/jobs",
            json={"title": "T", "description": "D", "location": "L"},
            headers=bearer("candidate-1", UserRole.CANDIDATE),
        )
        assert response.status_code == 403
        assert response.json()["message"] == "You do not have permission to perform this action"

    def test_recruiter_creates_a_job_with_201(self, client: TestClient, mocks: Mocks) -> None:
        mocks.user_lookup.get_recruiter_company_id.return_value = "company-1"
        mocks.jobs.save.side_effect = _echo

        response = client.post(
            "/api/v1/jobs",
            json={
                "title": "Backend Developer",
                "description": "Build things",
                "location": "Ho Chi Minh City",
                "salaryMin": 1000,
                "salaryMax": 2000,
            },
            headers=bearer(),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["message"] == "Job created successfully"
        assert body["data"]["status"] == "OPEN"
        assert body["data"]["employmentType"] == "FULL_TIME"
        assert body["data"]["workMode"] == "ONSITE"

    def test_create_without_company_profile_is_a_business_rule_error(
        self, client: TestClient, mocks: Mocks
    ) -> None:
        mocks.user_lookup.get_recruiter_company_id.return_value = None
        response = client.post(
            "/api/v1/jobs",
            json={"title": "T", "description": "D", "location": "L"},
            headers=bearer(),
        )
        assert response.status_code == 400
        assert response.json()["code"] == "JOB_COMPANY_PROFILE_REQUIRED"

    def test_missing_job_is_404_with_the_module_code(
        self, client: TestClient, mocks: Mocks
    ) -> None:
        mocks.jobs.find_by_id.return_value = None
        response = client.get("/api/v1/jobs/11111111-1111-4111-8111-111111111111")
        assert response.status_code == 404
        assert response.json()["code"] == "JOB_NOT_FOUND"

    def test_delete_returns_204_without_a_body(self, client: TestClient, mocks: Mocks) -> None:
        mocks.jobs.find_by_id.return_value = make_job()
        response = client.delete(
            "/api/v1/jobs/11111111-1111-4111-8111-111111111111", headers=bearer()
        )
        assert response.status_code == 204
        assert response.content == b""
        mocks.jobs.update.assert_awaited_once()

    def test_non_owner_cannot_close_a_job(self, client: TestClient, mocks: Mocks) -> None:
        mocks.jobs.find_by_id.return_value = make_job(posted_by_id="someone-else")
        response = client.patch(
            "/api/v1/jobs/11111111-1111-4111-8111-111111111111/close", headers=bearer()
        )
        assert response.status_code == 403
        assert response.json()["code"] == "JOB_NOT_OWNER"
