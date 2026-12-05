"""Port of the NestJS company specs (entity, commands, queries)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, MagicMock, create_autospec

import pytest
from sqlalchemy.exc import IntegrityError

from app.common.domain.unset import UNSET
from app.common.utils.slug import slug_base
from app.modules.company.application.commands.create_company_command import (
    CreateCompanyCommand,
    CreateCompanyHandler,
    CreateCompanyInput,
)
from app.modules.company.application.commands.delete_company_command import (
    DeleteCompanyCommand,
    DeleteCompanyHandler,
)
from app.modules.company.application.commands.update_company_command import (
    UpdateCompanyCommand,
    UpdateCompanyHandler,
    UpdateCompanyInput,
)
from app.modules.company.application.queries.get_company_query import (
    GetCompanyHandler,
    GetCompanyQuery,
)
from app.modules.company.application.queries.list_companies_query import (
    ListCompaniesHandler,
    ListCompaniesInput,
    ListCompaniesQuery,
)
from app.modules.company.domain.entities.company import Company, CompanyDetailsUpdate
from app.modules.company.domain.exceptions.company_exceptions import (
    CompanyAlreadyDeletedException,
    CompanyAlreadyExistsException,
    CompanyNotFoundException,
    CompanyOwnershipException,
    CompanySlugTakenException,
    InvalidLogoUrlException,
)
from app.modules.company.domain.repositories.company_repository import (
    ICompanyRepository,
    PaginatedCompanies,
)
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider


def make_company(**overrides: object) -> Company:
    fields: dict[str, object] = {
        "id": "company-1",
        "name": "Acme Inc",
        "slug": "acme-inc",
        "owner_id": "owner-1",
    }
    fields.update(overrides)
    return Company(**fields)  # type: ignore[arg-type]


def unique_violation(constraint: str | None) -> IntegrityError:
    """What SQLAlchemy raises for a Postgres unique violation (SQLSTATE 23505)."""
    orig = SimpleNamespace(sqlstate="23505", constraint_name=constraint)
    return IntegrityError("INSERT INTO companies ...", {}, orig)  # type: ignore[arg-type]


async def _echo(company: Company) -> Company:
    return company


@pytest.fixture
def companies() -> AsyncMock:
    repo = create_autospec(ICompanyRepository, instance=True)
    repo.find_by_owner_id.return_value = None
    repo.exists_by_slug.return_value = False
    repo.save_with_owner_link.side_effect = _echo
    repo.update.side_effect = _echo
    return repo


@pytest.fixture
def storage() -> MagicMock:
    provider = create_autospec(IFileStorageProvider, instance=True)
    provider.is_owned_url.return_value = True
    return provider


# ─── Entity ──────────────────────────────────────────────


class TestCompanyEntity:
    def test_optional_fields_default_to_none(self) -> None:
        company = make_company()
        assert company.logo_url is None
        assert company.size is None
        assert company.deleted_at is None

    def test_ensure_owner_accepts_the_owner(self) -> None:
        make_company().ensure_owner("owner-1")

    def test_ensure_owner_rejects_anyone_else(self) -> None:
        with pytest.raises(CompanyOwnershipException):
            make_company().ensure_owner("someone-else")

    def test_soft_delete_sets_deleted_at(self) -> None:
        company = make_company()
        company.soft_delete()
        assert company.deleted_at is not None
        assert company.is_deleted is True

    def test_soft_delete_twice_is_rejected(self) -> None:
        company = make_company()
        company.soft_delete()
        with pytest.raises(CompanyAlreadyDeletedException):
            company.soft_delete()

    def test_update_only_overwrites_sent_fields(self) -> None:
        company = make_company(description="Old", website="https://acme.com")
        company.update_details(CompanyDetailsUpdate(description="New"))
        assert company.description == "New"
        assert company.website == "https://acme.com"
        assert company.name == "Acme Inc"

    def test_update_can_clear_a_nullable_field(self) -> None:
        company = make_company(website="https://acme.com")
        company.update_details(CompanyDetailsUpdate(website=None))
        assert company.website is None

    def test_update_ignores_an_empty_name(self) -> None:
        company = make_company()
        company.update_details(CompanyDetailsUpdate(name=""))
        assert company.name == "Acme Inc"

    def test_update_size_type_province_ward(self) -> None:
        company = make_company()
        company.update_details(
            CompanyDetailsUpdate(
                size=CompanySize.SIZE_51_200,
                company_type=CompanyType.PRODUCT,
                province="Ha Noi",
                ward="Phuc Xa",
            )
        )
        assert company.size == CompanySize.SIZE_51_200
        assert company.company_type == CompanyType.PRODUCT
        assert (company.province, company.ward) == ("Ha Noi", "Phuc Xa")


# ─── Slug ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Acme Inc", "acme-inc"),
        ("  --Tech   Corp!!  ", "tech-corp"),
        ("Công ty Phần mềm Việt", "cong-ty-phan-mem-viet"),
        # đ is a separate letter, not d + a combining mark: NFD leaves it alone.
        ("Đông Á", "ong-a"),
        ("ACME_42", "acme-42"),
    ],
)
def test_slug_base_matches_the_nest_algorithm(name: str, slug: str) -> None:
    assert slug_base(name) == slug


# ─── Commands ────────────────────────────────────────────


class TestCreateCompanyHandler:
    @pytest.fixture
    def handler(self, companies, storage) -> CreateCompanyHandler:
        return CreateCompanyHandler(companies, storage)

    @staticmethod
    def command(**overrides: object) -> CreateCompanyCommand:
        return CreateCompanyCommand("owner-1", CreateCompanyInput(name="Acme Inc", **overrides))  # type: ignore[arg-type]

    async def test_owner_already_has_a_company(self, handler, companies) -> None:
        companies.find_by_owner_id.return_value = make_company()
        with pytest.raises(CompanyAlreadyExistsException):
            await handler.execute(self.command())
        companies.save_with_owner_link.assert_not_called()

    async def test_creates_with_owner_link_and_returns_the_dto(self, handler, companies) -> None:
        result = await handler.execute(self.command())
        assert result.slug == "acme-inc"
        saved: Company = companies.save_with_owner_link.await_args.args[0]
        assert (saved.name, saved.owner_id) == ("Acme Inc", "owner-1")
        companies.save.assert_not_called()

    async def test_appends_a_suffix_when_the_slug_is_taken(self, handler, companies) -> None:
        companies.exists_by_slug.side_effect = lambda slug: slug in ("acme-inc", "acme-inc-2")
        result = await handler.execute(self.command())
        assert result.slug == "acme-inc-3"

    async def test_owner_race_becomes_already_exists(self, handler, companies) -> None:
        companies.save_with_owner_link.side_effect = unique_violation(
            "companies_ownerId_active_key"
        )
        with pytest.raises(CompanyAlreadyExistsException):
            await handler.execute(self.command())

    async def test_slug_race_becomes_slug_taken(self, handler, companies) -> None:
        companies.save_with_owner_link.side_effect = unique_violation("companies_slug_key")
        with pytest.raises(CompanySlugTakenException):
            await handler.execute(self.command())

    async def test_other_errors_are_rethrown_untouched(self, handler, companies) -> None:
        companies.save_with_owner_link.side_effect = RuntimeError("DB is down")
        with pytest.raises(RuntimeError, match="DB is down"):
            await handler.execute(self.command())

    async def test_rejects_a_foreign_logo_url(self, handler, companies, storage) -> None:
        storage.is_owned_url.return_value = False
        with pytest.raises(InvalidLogoUrlException):
            await handler.execute(self.command(logo_url="https://attacker.example/track.png"))
        companies.save_with_owner_link.assert_not_called()


class TestUpdateCompanyHandler:
    @pytest.fixture
    def handler(self, companies, storage) -> UpdateCompanyHandler:
        return UpdateCompanyHandler(companies, storage)

    async def test_company_not_found(self, handler, companies) -> None:
        companies.find_by_id.return_value = None
        with pytest.raises(CompanyNotFoundException):
            await handler.execute(
                UpdateCompanyCommand("owner-1", "company-1", UpdateCompanyInput())
            )

    async def test_rejects_a_non_owner(self, handler, companies) -> None:
        companies.find_by_id.return_value = make_company()
        with pytest.raises(CompanyOwnershipException):
            await handler.execute(
                UpdateCompanyCommand("intruder", "company-1", UpdateCompanyInput(name="Hijacked"))
            )
        companies.update.assert_not_called()

    async def test_updates_and_persists(self, handler, companies) -> None:
        companies.find_by_id.return_value = make_company()
        result = await handler.execute(
            UpdateCompanyCommand(
                "owner-1", "company-1", UpdateCompanyInput(name="Acme 2", description="New")
            )
        )
        companies.update.assert_awaited_once_with(ANY)
        assert (result.name, result.description) == ("Acme 2", "New")
        # Renaming keeps the slug, as in NestJS.
        assert result.slug == "acme-inc"

    async def test_rejects_a_foreign_logo_url(self, handler, companies, storage) -> None:
        companies.find_by_id.return_value = make_company()
        storage.is_owned_url.return_value = False
        with pytest.raises(InvalidLogoUrlException):
            await handler.execute(
                UpdateCompanyCommand(
                    "owner-1", "company-1", UpdateCompanyInput(logo_url="https://evil.example/x")
                )
            )
        companies.update.assert_not_called()

    def test_input_defaults_to_unset(self) -> None:
        assert UpdateCompanyInput().logo_url is UNSET


class TestDeleteCompanyHandler:
    async def test_company_not_found(self, companies) -> None:
        companies.find_by_id.return_value = None
        with pytest.raises(CompanyNotFoundException):
            await DeleteCompanyHandler(companies).execute(
                DeleteCompanyCommand("owner-1", "company-1")
            )

    async def test_rejects_a_non_owner(self, companies) -> None:
        companies.find_by_id.return_value = make_company()
        with pytest.raises(CompanyOwnershipException):
            await DeleteCompanyHandler(companies).execute(
                DeleteCompanyCommand("intruder", "company-1")
            )
        companies.update.assert_not_called()

    async def test_soft_deletes_and_persists(self, companies) -> None:
        company = make_company()
        companies.find_by_id.return_value = company
        await DeleteCompanyHandler(companies).execute(DeleteCompanyCommand("owner-1", "company-1"))
        companies.update.assert_awaited_once_with(company)
        assert company.is_deleted is True


# ─── Queries ─────────────────────────────────────────────


class TestCompanyQueries:
    async def test_get_missing_company(self, companies) -> None:
        companies.find_by_id.return_value = None
        with pytest.raises(CompanyNotFoundException):
            await GetCompanyHandler(companies).execute(GetCompanyQuery("company-1"))

    async def test_get_returns_the_dto(self, companies) -> None:
        companies.find_by_id.return_value = make_company()
        result = await GetCompanyHandler(companies).execute(GetCompanyQuery("company-1"))
        assert (result.id, result.slug) == ("company-1", "acme-inc")

    async def test_list_passes_input_through_and_echoes_page(self, companies) -> None:
        companies.find_all_paginated.return_value = PaginatedCompanies(
            companies=[make_company()], total=11
        )
        result = await ListCompaniesHandler(companies).execute(
            ListCompaniesQuery(ListCompaniesInput(page=2, limit=10, keyword="acme"))
        )
        companies.find_all_paginated.assert_awaited_once_with(2, 10, "acme")
        assert (result.total, result.page, result.limit) == (11, 2, 10)
        assert [c.id for c in result.companies] == ["company-1"]
