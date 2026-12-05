"""API tests: the real app (routing, guards, validation, error envelope) with
every repository/port replaced by a mock, so no database or Redis is needed."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.bootstrap import create_api_app
from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.common.security.jwt_service import JwtService
from app.modules.auth.application.ports.auth_user_repository_port import IAuthUserRepositoryPort
from app.modules.auth.application.ports.login_attempt_tracker_port import (
    ILoginAttemptTrackerPort,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.company.domain.repositories.company_repository import ICompanyRepository
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.company_lookup_port import ICompanyLookupPort
from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.application.ports.user_lookup_port import IUserLookupPort
from app.modules.job.domain.repositories.job_repository import IJobRepository
from app.modules.permission.application.permissions_service import PermissionsService
from tests.factories import make_settings

SETTINGS = make_settings()

GRANTS: dict[str, frozenset[str]] = {
    UserRole.RECRUITER: frozenset(
        p.value
        for p in (
            Permission.JOB_CREATE,
            Permission.JOB_UPDATE,
            Permission.JOB_DELETE,
            Permission.JOB_READ_OWN,
            Permission.COMPANY_CREATE,
            Permission.COMPANY_UPDATE,
            Permission.COMPANY_DELETE,
            Permission.CONVERSATION_CREATE,
        )
    ),
    UserRole.CANDIDATE: frozenset(),
}


class FakePermissionsService:
    """Stands in for the DB-backed role_permissions lookup."""

    async def get_permissions_for_role(self, role_name: str) -> frozenset[str]:
        return GRANTS.get(role_name, frozenset())

    def invalidate_cache(self) -> None:
        pass


@dataclass
class Mocks:
    users: AsyncMock
    refresh_tokens: AsyncMock
    login_attempts: AsyncMock
    jobs: AsyncMock
    user_lookup: AsyncMock
    category_lookup: AsyncMock
    company_lookup: AsyncMock
    skill_lookup: AsyncMock
    companies: AsyncMock
    storage: MagicMock


@pytest.fixture
def mocks() -> Mocks:
    m = Mocks(
        users=create_autospec(IAuthUserRepositoryPort, instance=True),
        refresh_tokens=create_autospec(IRefreshTokenRepositoryPort, instance=True),
        login_attempts=create_autospec(ILoginAttemptTrackerPort, instance=True),
        jobs=create_autospec(IJobRepository, instance=True),
        user_lookup=create_autospec(IUserLookupPort, instance=True),
        category_lookup=create_autospec(ICategoryLookupPort, instance=True),
        company_lookup=create_autospec(ICompanyLookupPort, instance=True),
        skill_lookup=create_autospec(ISkillLookupPort, instance=True),
        companies=create_autospec(ICompanyRepository, instance=True),
        storage=create_autospec(IFileStorageProvider, instance=True),
    )
    m.storage.is_owned_url.return_value = True
    m.login_attempts.is_locked.return_value = False
    m.category_lookup.find_many_by_ids.return_value = {}
    m.company_lookup.find_many_by_ids.return_value = {}
    m.skill_lookup.find_many_by_ids.return_value = {}
    return m


@pytest.fixture
def client(mocks: Mocks) -> Iterator[TestClient]:
    app = create_api_app(SETTINGS, run_scheduler=False)
    container = app.state.container
    container.override(PermissionsService, FakePermissionsService())
    container.override(IAuthUserRepositoryPort, mocks.users)
    container.override(IRefreshTokenRepositoryPort, mocks.refresh_tokens)
    container.override(ILoginAttemptTrackerPort, mocks.login_attempts)
    container.override(IJobRepository, mocks.jobs)
    container.override(IUserLookupPort, mocks.user_lookup)
    container.override(ICategoryLookupPort, mocks.category_lookup)
    container.override(ICompanyLookupPort, mocks.company_lookup)
    container.override(ISkillLookupPort, mocks.skill_lookup)
    container.override(ICompanyRepository, mocks.companies)
    container.override(IFileStorageProvider, mocks.storage)
    with TestClient(app) as test_client:
        yield test_client


def bearer(user_id: str = "recruiter-1", role: str = UserRole.RECRUITER) -> dict[str, str]:
    token = JwtService().sign(
        {"sub": user_id, "email": f"{user_id}@example.test", "role": str(role)},
        secret=SETTINGS.jwt_secret,
        expires_in=SETTINGS.jwt_expiration,
    )
    return {"Authorization": f"Bearer {token}"}
