"""Port of the NestJS job-alert specs (create/delete/list handlers, digest
command), plus the job-search adapter, the DTO and the cron registration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, call, create_autospec

import pytest
from pydantic import ValidationError

from app.common.utils.time import utcnow
from app.common.validators.rules import validation_messages
from app.modules.job.domain.repositories.job_repository import IJobRepository, PaginatedJobs
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job_alert.application.commands.create_saved_search_command import (
    CreateSavedSearchCommand,
    CreateSavedSearchHandler,
    CreateSavedSearchInput,
)
from app.modules.job_alert.application.commands.delete_saved_search_command import (
    DeleteSavedSearchCommand,
    DeleteSavedSearchHandler,
)
from app.modules.job_alert.application.commands.send_job_alert_digests_command import (
    SendJobAlertDigestsCommand,
    SendJobAlertDigestsHandler,
)
from app.modules.job_alert.application.ports.category_lookup_port import (
    IJobAlertCategoryLookupPort,
)
from app.modules.job_alert.application.ports.job_search_port import (
    IJobAlertJobSearchPort,
    JobDigestItem,
    JobDigestResult,
    JobSearchFilters,
)
from app.modules.job_alert.application.ports.mail_port import IJobAlertMailPort
from app.modules.job_alert.application.ports.user_lookup_port import (
    IJobAlertUserLookupPort,
    UserEmailLookupResult,
)
from app.modules.job_alert.application.queries.list_my_saved_searches_query import (
    ListMySavedSearchesHandler,
    ListMySavedSearchesQuery,
)
from app.modules.job_alert.domain.entities.saved_search import SavedSearch
from app.modules.job_alert.domain.exceptions.job_alert_exceptions import (
    SavedSearchCategoryNotFoundException,
    SavedSearchNotFoundException,
    SavedSearchOwnershipException,
    TooManySavedSearchesException,
)
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
    PaginatedSavedSearches,
)
from app.modules.job_alert.infrastructure.adapters.job_search_adapter import (
    JobAlertJobSearchAdapter,
)
from app.modules.job_alert.job_alert_module import job_alert_module
from app.modules.job_alert.presentation.dtos.create_saved_search_dto import CreateSavedSearchDto


async def _echo(saved_search: SavedSearch) -> SavedSearch:
    return saved_search


@pytest.fixture
def repo() -> AsyncMock:
    r = create_autospec(ISavedSearchRepository, instance=True)
    r.count_by_user_id.return_value = 0
    r.find_batch.return_value = []
    r.save.side_effect = _echo
    return r


# ─── CreateSavedSearch ───────────────────────────────────────


class TestCreateSavedSearch:
    @pytest.fixture
    def categories(self) -> AsyncMock:
        return create_autospec(IJobAlertCategoryLookupPort, instance=True)

    @pytest.fixture
    def handler(self, repo, categories) -> CreateSavedSearchHandler:  # type: ignore[no-untyped-def]
        return CreateSavedSearchHandler(repo, categories)

    async def test_refuses_at_the_cap_before_checking_the_category(
        self, handler, repo, categories
    ) -> None:  # type: ignore[no-untyped-def]
        repo.count_by_user_id.return_value = 20
        with pytest.raises(TooManySavedSearchesException):
            await handler.execute(
                CreateSavedSearchCommand("user-1", CreateSavedSearchInput(keyword="backend"))
            )
        categories.exists.assert_not_called()
        repo.save.assert_not_called()

    async def test_allows_the_twentieth(self, handler, repo) -> None:  # type: ignore[no-untyped-def]
        repo.count_by_user_id.return_value = 19
        await handler.execute(CreateSavedSearchCommand("user-1", CreateSavedSearchInput()))
        repo.save.assert_awaited_once()

    async def test_unknown_category(self, handler, repo, categories) -> None:  # type: ignore[no-untyped-def]
        categories.exists.return_value = False
        with pytest.raises(SavedSearchCategoryNotFoundException):
            await handler.execute(
                CreateSavedSearchCommand("user-1", CreateSavedSearchInput(category_id="cat-1"))
            )
        repo.save.assert_not_called()

    async def test_skips_the_category_check_without_a_category(
        self, handler, repo, categories
    ) -> None:  # type: ignore[no-untyped-def]
        await handler.execute(
            CreateSavedSearchCommand("user-1", CreateSavedSearchInput(keyword="backend"))
        )
        categories.exists.assert_not_called()
        repo.save.assert_awaited_once()

    async def test_saves_with_unset_fields_as_none(self, handler, repo, categories) -> None:  # type: ignore[no-untyped-def]
        categories.exists.return_value = True

        result = await handler.execute(
            CreateSavedSearchCommand("user-1", CreateSavedSearchInput(category_id="cat-1"))
        )

        saved: SavedSearch = repo.save.await_args.args[0]
        assert (saved.user_id, saved.category_id) == ("user-1", "cat-1")
        assert (saved.keyword, saved.location, saved.employment_type, saved.work_mode) == (
            None,
            None,
            None,
            None,
        )
        assert result.category_id == "cat-1"

    async def test_converts_enum_filters(self, handler, repo) -> None:  # type: ignore[no-untyped-def]
        result = await handler.execute(
            CreateSavedSearchCommand(
                "user-1", CreateSavedSearchInput(employment_type="FULL_TIME", work_mode="REMOTE")
            )
        )
        saved: SavedSearch = repo.save.await_args.args[0]
        assert saved.employment_type is EmploymentType.FULL_TIME
        assert (result.employment_type, result.work_mode) == ("FULL_TIME", "REMOTE")


# ─── DeleteSavedSearch ───────────────────────────────────────


class TestDeleteSavedSearch:
    async def test_unknown(self, repo) -> None:  # type: ignore[no-untyped-def]
        repo.find_by_id.return_value = None
        with pytest.raises(SavedSearchNotFoundException):
            await DeleteSavedSearchHandler(repo).execute(DeleteSavedSearchCommand("user-1", "ss-1"))

    async def test_not_the_owner(self, repo) -> None:  # type: ignore[no-untyped-def]
        repo.find_by_id.return_value = SavedSearch(id="ss-1", user_id="someone-else")
        with pytest.raises(SavedSearchOwnershipException):
            await DeleteSavedSearchHandler(repo).execute(DeleteSavedSearchCommand("user-1", "ss-1"))
        repo.delete.assert_not_called()

    async def test_deletes_when_owned(self, repo) -> None:  # type: ignore[no-untyped-def]
        repo.find_by_id.return_value = SavedSearch(id="ss-1", user_id="user-1")
        await DeleteSavedSearchHandler(repo).execute(DeleteSavedSearchCommand("user-1", "ss-1"))
        repo.delete.assert_awaited_once_with("ss-1")


# ─── ListMySavedSearches ─────────────────────────────────────


class TestListMySavedSearches:
    async def test_returns_the_users_dtos_with_pagination(self, repo) -> None:  # type: ignore[no-untyped-def]
        repo.find_all_by_user_id.return_value = PaginatedSavedSearches(
            saved_searches=[SavedSearch(id="ss-1", user_id="user-1", keyword="backend")], total=1
        )

        result = await ListMySavedSearchesHandler(repo).execute(ListMySavedSearchesQuery("user-1"))

        repo.find_all_by_user_id.assert_awaited_once_with("user-1", skip=0, take=20)
        assert len(result.saved_searches) == 1
        assert result.saved_searches[0].keyword == "backend"
        assert (result.total, result.page, result.limit) == (1, 1, 20)

    async def test_skip_and_take_for_a_page(self, repo) -> None:  # type: ignore[no-untyped-def]
        repo.find_all_by_user_id.return_value = PaginatedSavedSearches(saved_searches=[], total=0)
        await ListMySavedSearchesHandler(repo).execute(ListMySavedSearchesQuery("user-1", 2, 10))
        repo.find_all_by_user_id.assert_awaited_once_with("user-1", skip=10, take=10)


# ─── SendJobAlertDigests ─────────────────────────────────────


def search(n: int, keyword: str = "backend") -> SavedSearch:
    return SavedSearch(id=f"ss-{n}", user_id=f"user-{n}", keyword=keyword)


def jobs(*items: JobDigestItem, total: int | None = None) -> JobDigestResult:
    return JobDigestResult(items=list(items), total=len(items) if total is None else total)


BACKEND = JobDigestItem(title="Backend Dev", location="Remote", company_name="Acme")


class TestSendJobAlertDigests:
    @pytest.fixture
    def job_search(self) -> AsyncMock:
        return create_autospec(IJobAlertJobSearchPort, instance=True)

    @pytest.fixture
    def users(self) -> AsyncMock:
        return create_autospec(IJobAlertUserLookupPort, instance=True)

    @pytest.fixture
    def mail(self) -> AsyncMock:
        return create_autospec(IJobAlertMailPort, instance=True)

    @pytest.fixture
    def handler(self, repo, job_search, users, mail) -> SendJobAlertDigestsHandler:  # type: ignore[no-untyped-def]
        return SendJobAlertDigestsHandler(repo, job_search, users, mail)

    @staticmethod
    def single_batch(repo: AsyncMock, searches: list[SavedSearch]) -> None:
        repo.find_batch.side_effect = [searches, []]

    async def test_no_saved_searches(self, handler, mail) -> None:  # type: ignore[no-untyped-def]
        await handler.execute(SendJobAlertDigestsCommand())
        mail.send_email.assert_not_called()

    async def test_skips_a_search_with_no_new_jobs(
        self, handler, repo, job_search, users, mail
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1)])
        job_search.find_recent_matching_jobs.return_value = jobs()

        await handler.execute(SendJobAlertDigestsCommand())

        users.find_by_id.assert_not_called()
        mail.send_email.assert_not_called()

    async def test_skips_a_deleted_owner(self, handler, repo, job_search, users, mail) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1)])
        job_search.find_recent_matching_jobs.return_value = jobs(BACKEND)
        users.find_by_id.return_value = None

        await handler.execute(SendJobAlertDigestsCommand())

        mail.send_email.assert_not_called()

    async def test_emails_a_digest_with_the_real_total(
        self, handler, repo, job_search, users, mail
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1)])
        job_search.find_recent_matching_jobs.return_value = jobs(
            BACKEND, JobDigestItem(title="API Engineer", location="HCMC", company_name=None)
        )
        users.find_by_id.return_value = UserEmailLookupResult("user@example.com")

        await handler.execute(SendJobAlertDigestsCommand())

        options = mail.send_email.await_args.args[0]
        assert options.to == "user@example.com"
        assert options.subject == "2 new job(s) matching your saved search"
        assert options.html == (
            "<p>Here are new jobs matching your saved search:</p><ul>"
            "<li>Backend Dev — Acme (Remote)</li><li>API Engineer —  (HCMC)</li></ul>"
        )
        assert options.text == "Backend Dev — Remote\nAPI Engineer — HCMC"

    async def test_notes_the_true_count_when_truncated(
        self, handler, repo, job_search, users, mail
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1)])
        job_search.find_recent_matching_jobs.return_value = jobs(BACKEND, total=36)
        users.find_by_id.return_value = UserEmailLookupResult("user@example.com")

        await handler.execute(SendJobAlertDigestsCommand())

        options = mail.send_email.await_args.args[0]
        assert options.subject == "36 new job(s) matching your saved search"
        assert "and 35 more" in options.html
        assert options.text.endswith("\n...and 35 more")

    async def test_searches_the_last_day_with_the_saved_filters(
        self, handler, repo, job_search
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(
            repo,
            [
                SavedSearch(
                    id="ss-1", user_id="u", location="HCMC", employment_type=EmploymentType.CONTRACT
                )
            ],
        )
        job_search.find_recent_matching_jobs.return_value = jobs()

        await handler.execute(SendJobAlertDigestsCommand())

        filters, since = job_search.find_recent_matching_jobs.await_args.args
        assert filters == JobSearchFilters(location="HCMC", employment_type="CONTRACT")
        assert abs(utcnow() - timedelta(days=1) - since) < timedelta(seconds=5)

    async def test_one_digest_per_matching_search(
        self, handler, repo, job_search, users, mail
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1), search(2, "frontend")])
        job_search.find_recent_matching_jobs.return_value = jobs(
            JobDigestItem(title="A Job", location="Remote", company_name="Acme")
        )

        async def by_id(user_id: str) -> UserEmailLookupResult:
            return UserEmailLookupResult(f"{user_id}@example.com")

        users.find_by_id.side_effect = by_id

        await handler.execute(SendJobAlertDigestsCommand())

        recipients = sorted(c.args[0].to for c in mail.send_email.await_args_list)
        assert recipients == ["user-1@example.com", "user-2@example.com"]

    async def test_a_failure_does_not_stop_the_others(
        self, handler, repo, job_search, users, mail
    ) -> None:  # type: ignore[no-untyped-def]
        self.single_batch(repo, [search(1), search(2)])
        job_search.find_recent_matching_jobs.return_value = jobs(BACKEND)
        users.find_by_id.return_value = UserEmailLookupResult("user@example.com")
        mail.send_email.side_effect = [RuntimeError("SMTP rejected recipient"), None]

        assert await handler.execute(SendJobAlertDigestsCommand()) is None

        assert mail.send_email.await_count == 2

    async def test_pages_through_batches_by_cursor(self, handler, repo, job_search) -> None:  # type: ignore[no-untyped-def]
        repo.find_batch.side_effect = [[search(0), search(1)], []]
        job_search.find_recent_matching_jobs.return_value = jobs()

        await handler.execute(SendJobAlertDigestsCommand())

        assert repo.find_batch.await_args_list == [
            call(cursor=None, take=200),
            call(cursor="ss-1", take=200),
        ]

    async def test_caps_concurrent_sends(self, handler, repo, job_search) -> None:  # type: ignore[no-untyped-def]
        import asyncio

        in_flight = peak = 0

        async def slow(filters, since) -> JobDigestResult:  # type: ignore[no-untyped-def]
            nonlocal in_flight, peak
            in_flight += 1
            peak = max(peak, in_flight)
            await asyncio.sleep(0.001)
            in_flight -= 1
            return jobs()

        repo.find_batch.side_effect = [[search(i) for i in range(40)], []]
        job_search.find_recent_matching_jobs.side_effect = slow

        await handler.execute(SendJobAlertDigestsCommand())

        assert job_search.find_recent_matching_jobs.await_count == 40
        assert peak == 15


# ─── Job-search adapter ──────────────────────────────────────


async def test_job_search_adapter_queries_new_jobs_and_keeps_the_real_total() -> None:
    repo = create_autospec(IJobRepository, instance=True)
    repo.find_all_paginated.return_value = PaginatedJobs(
        jobs=[
            SimpleNamespace(
                title="Backend Dev", location="Remote", company=SimpleNamespace(name="Acme")
            ),
            SimpleNamespace(title="API Engineer", location="HCMC", company=None),
        ],
        total=73,
    )
    since = datetime(2026, 1, 1, tzinfo=UTC)

    result = await JobAlertJobSearchAdapter(repo).find_recent_matching_jobs(
        JobSearchFilters(keyword="go", work_mode="REMOTE", category_id="cat-1"), since
    )

    params = repo.find_all_paginated.await_args.args[0]
    assert (params.page, params.limit, params.created_after) == (1, 50, since)
    assert (params.keyword, params.work_mode, params.category_id) == ("go", "REMOTE", "cat-1")
    assert params.location is None
    assert result.total == 73
    assert result.items == [
        JobDigestItem(title="Backend Dev", location="Remote", company_name="Acme"),
        JobDigestItem(title="API Engineer", location="HCMC", company_name=None),
    ]


# ─── DTO and module wiring ───────────────────────────────────


def dto_errors(body: dict) -> list[str]:  # type: ignore[type-arg]
    with pytest.raises(ValidationError) as raised:
        CreateSavedSearchDto.model_validate(body)
    return validation_messages(raised.value)


def test_dto_accepts_an_empty_body() -> None:
    assert CreateSavedSearchDto.model_validate({}).to_input() == CreateSavedSearchInput()


def test_dto_checks_types_and_enums() -> None:
    assert dto_errors({"keyword": 1, "employmentType": "FREELANCE", "workMode": "x"}) == [
        "keyword must be a string",
        "employmentType must be one of the following values: "
        "FULL_TIME, PART_TIME, CONTRACT, INTERNSHIP",
        "workMode must be one of the following values: ONSITE, HYBRID, REMOTE",
    ]


def test_dto_category_id_is_any_string() -> None:
    # @IsString only, as in Nest: an unknown id is a 404 from the handler instead.
    assert CreateSavedSearchDto.model_validate({"categoryId": "cat-1"}).category_id == "cat-1"


def test_dto_rejects_unknown_properties() -> None:
    assert dto_errors({"salaryMin": 1}) == ["property salaryMin should not exist"]


def test_digest_cron_runs_daily_at_seven() -> None:
    [cron] = job_alert_module.cron_jobs
    assert cron.name == "job-alert-digest"
    assert cron.trigger == {"hour": 7, "minute": 0}
