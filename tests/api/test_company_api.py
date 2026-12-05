"""HTTP contract of /companies."""

from __future__ import annotations

from datetime import datetime

from fastapi.testclient import TestClient

from app.common.enums.user_role import UserRole
from app.modules.company.domain.entities.company import Company
from app.modules.company.domain.repositories.company_repository import PaginatedCompanies

from .conftest import Mocks, bearer

COMPANY_ID = "22222222-2222-4222-8222-222222222222"


def make_company(**overrides: object) -> Company:
    fields: dict[str, object] = {
        "id": COMPANY_ID,
        "name": "Acme Inc",
        "slug": "acme-inc",
        "owner_id": "recruiter-1",
        "created_at": datetime(2026, 1, 1),
        "updated_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return Company(**fields)  # type: ignore[arg-type]


async def _echo(company: Company) -> Company:
    return company


def test_list_is_public_with_pagination_metadata(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_all_paginated.return_value = PaginatedCompanies(
        companies=[make_company()], total=1
    )
    response = client.get("/api/v1/companies?keyword=acme")
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Companies retrieved successfully"
    assert body["metadata"] == {"total": 1, "page": 1, "limit": 10}
    assert list(body["data"][0]) == [
        "id",
        "name",
        "slug",
        "logoUrl",
        "description",
        "website",
        "size",
        "companyType",
        "address",
        "province",
        "ward",
        "ownerId",
        "createdAt",
        "updatedAt",
    ]
    mocks.companies.find_all_paginated.assert_awaited_once_with(1, 10, "acme")


def test_get_missing_company_is_404(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_id.return_value = None
    response = client.get(f"/api/v1/companies/{COMPANY_ID}")
    assert response.status_code == 404
    assert response.json()["code"] == "COMPANY_NOT_FOUND"


def test_recruiter_creates_a_company_with_201(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_owner_id.return_value = None
    mocks.companies.exists_by_slug.return_value = False
    mocks.companies.save_with_owner_link.side_effect = _echo

    response = client.post(
        "/api/v1/companies",
        json={"name": "Acme Inc", "size": "SIZE_11_50", "website": "https://acme.com"},
        headers=bearer(),
    )

    assert response.status_code == 201
    data = response.json()["data"]
    assert (data["slug"], data["size"], data["ownerId"]) == (
        "acme-inc",
        "SIZE_11_50",
        "recruiter-1",
    )


def test_second_company_is_409(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_owner_id.return_value = make_company()
    response = client.post("/api/v1/companies", json={"name": "Acme Inc"}, headers=bearer())
    assert response.status_code == 409
    assert response.json()["code"] == "COMPANY_ALREADY_EXISTS"


def test_candidate_cannot_create_a_company(client: TestClient) -> None:
    response = client.post(
        "/api/v1/companies",
        json={"name": "Acme Inc"},
        headers=bearer("candidate-1", UserRole.CANDIDATE),
    )
    assert response.status_code == 403


def test_create_validation_messages(client: TestClient) -> None:
    response = client.post(
        "/api/v1/companies",
        json={"logoUrl": "not a url", "size": "HUGE", "ward": "x" * 201},
        headers=bearer(),
    )
    assert response.status_code == 400
    message = response.json()["message"]
    for expected in (
        "name must be shorter than or equal to 200 characters",
        "name should not be empty",
        "name must be a string",
        "logoUrl must be a URL address",
        "size must be one of the following values: SIZE_1_10, SIZE_11_50, SIZE_51_200, "
        "SIZE_201_500, SIZE_500_PLUS",
        "ward must be shorter than or equal to 200 characters",
    ):
        assert expected in message


def test_foreign_logo_url_is_rejected(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_owner_id.return_value = None
    mocks.storage.is_owned_url.return_value = False
    response = client.post(
        "/api/v1/companies",
        json={"name": "Acme Inc", "logoUrl": "https://tracker.example/pixel.png"},
        headers=bearer(),
    )
    assert response.status_code == 400
    assert response.json()["code"] == "COMPANY_INVALID_LOGO_URL"


def test_patch_only_touches_sent_fields(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_id.return_value = make_company(
        website="https://acme.com", description="Old"
    )
    mocks.companies.update.side_effect = _echo
    response = client.patch(
        f"/api/v1/companies/{COMPANY_ID}", json={"description": None}, headers=bearer()
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["description"] is None
    assert data["website"] == "https://acme.com"


def test_non_owner_cannot_update(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_id.return_value = make_company(owner_id="someone-else")
    response = client.patch(
        f"/api/v1/companies/{COMPANY_ID}", json={"name": "Mine now"}, headers=bearer()
    )
    assert response.status_code == 403
    assert response.json()["code"] == "COMPANY_NOT_OWNER"


def test_delete_returns_204(client: TestClient, mocks: Mocks) -> None:
    mocks.companies.find_by_id.return_value = make_company()
    response = client.delete(f"/api/v1/companies/{COMPANY_ID}", headers=bearer())
    assert response.status_code == 204
    assert response.content == b""
    saved: Company = mocks.companies.update.await_args.args[0]
    assert saved.is_deleted
