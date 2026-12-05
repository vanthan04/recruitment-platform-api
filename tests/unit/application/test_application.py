"""Port of the NestJS application-module specs (entity, commands, queries, notes and star)."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest
from sqlalchemy.exc import IntegrityError

from app.common.events.event_bus import EventBus
from app.common.exceptions.domain_exception import (
    DuplicateEntityException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)
from app.modules.application.application.commands.add_application_note_command import (
    AddApplicationNoteCommand,
    AddApplicationNoteHandler,
)
from app.modules.application.application.commands.apply_job_command import (
    ApplyJobCommand,
    ApplyJobHandler,
    ApplyJobInput,
)
from app.modules.application.application.commands.delete_application_note_command import (
    DeleteApplicationNoteCommand,
    DeleteApplicationNoteHandler,
)
from app.modules.application.application.commands.set_application_starred_command import (
    SetApplicationStarredCommand,
    SetApplicationStarredHandler,
)
from app.modules.application.application.commands.update_application_status_command import (
    UpdateApplicationStatusCommand,
    UpdateApplicationStatusHandler,
)
from app.modules.application.application.commands.withdraw_application_command import (
    WithdrawApplicationCommand,
    WithdrawApplicationHandler,
)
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
from app.modules.application.application.queries.get_application_status_history_query import (
    GetApplicationStatusHistoryHandler,
    GetApplicationStatusHistoryQuery,
)
from app.modules.application.application.queries.get_job_stats_query import (
    GetJobStatsHandler,
    GetJobStatsQuery,
)
from app.modules.application.application.queries.list_application_notes_query import (
    ListApplicationNotesHandler,
    ListApplicationNotesQuery,
)
from app.modules.application.application.queries.list_applications_by_job_query import (
    ListApplicationsByJobHandler,
    ListApplicationsByJobQuery,
)
from app.modules.application.application.queries.list_my_applications_query import (
    ListMyApplicationsHandler,
    ListMyApplicationsQuery,
)
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.exceptions.application_exceptions import (
    AlreadyAppliedException,
    ApplicationHistoryViewNotAllowedException,
    ApplicationNoteInvalidException,
    ApplicationNoteNotFoundException,
    ApplicationOwnershipException,
    CvNotPublishedException,
    CvOwnershipException,
    InvalidApplicationStatusTransitionException,
    JobApplicationNotFoundException,
    JobNotAcceptingApplicationsException,
    JobPostingExpiredException,
    JobPostingRemovedException,
    ReferencedCvDeletedException,
    ReferencedCvNotFoundException,
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    APPLICATION_NOTE_MAX_LENGTH,
    ApplicationNoteRecord,
    CreateApplicationNoteInput,
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    ApplicationStatusHistoryEntry,
    CreateApplicationStatusHistoryInput,
    IApplicationStatusHistoryRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
    PaginatedApplications,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus
from app.modules.application.infrastructure.events.application_status_changed_event import (
    APPLICATION_STATUS_CHANGED_EVENT,
)
from app.modules.application.infrastructure.events.application_withdrawn_event import (
    APPLICATION_WITHDRAWN_EVENT,
)
from app.modules.application.infrastructure.events.job_applied_event import JOB_APPLIED_EVENT

S = ApplicationStatus


def make_application(**overrides: Any) -> JobApplication:
    fields: dict[str, Any] = {
        "id": "app-1",
        "user_id": "candidate-1",
        "job_id": "job-1",
        "cv_id": "cv-1",
        "status": S.APPLIED,
    }
    fields.update(overrides)
    return JobApplication(**fields)


def make_job(**overrides: Any) -> JobLookupResult:
    fields: dict[str, Any] = {
        "id": "job-1",
        "title": "Backend Developer",
        "posted_by_id": "recruiter-1",
        "is_open": True,
        "is_expired": False,
        "is_deleted": False,
        "view_count": 0,
    }
    fields.update(overrides)
    return JobLookupResult(**fields)


def make_cv(**overrides: Any) -> CvLookupResult:
    fields: dict[str, Any] = {
        "id": "cv-1",
        "user_id": "candidate-1",
        "is_published": True,
        "is_deleted": False,
    }
    fields.update(overrides)
    return CvLookupResult(**fields)


def make_note(**overrides: Any) -> ApplicationNoteRecord:
    fields: dict[str, Any] = {
        "id": "note-1",
        "application_id": "app-1",
        "author_id": "recruiter-1",
        "content": "Good fundamentals",
        "created_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return ApplicationNoteRecord(**fields)


async def _echo(item: Any) -> Any:
    return item


async def _echo_first(item: Any, *_: Any) -> Any:
    return item


@pytest.fixture
def applications() -> AsyncMock:
    repo = create_autospec(IJobApplicationRepository, instance=True)
    repo.find_by_user_id_and_job_id.return_value = None
    repo.save.side_effect = _echo
    repo.update_with_status_history.side_effect = _echo_first
    return repo


@pytest.fixture
def jobs() -> AsyncMock:
    port = create_autospec(IJobLookupPort, instance=True)
    port.find_by_id.return_value = make_job()
    return port


@pytest.fixture
def cvs() -> AsyncMock:
    port = create_autospec(ICvLookupPort, instance=True)
    port.find_by_id.return_value = make_cv()
    return port


@pytest.fixture
def users() -> AsyncMock:
    port = create_autospec(IApplicationUserLookupPort, instance=True)
    port.find_many_by_ids.return_value = {}
    return port


@pytest.fixture
def annotations() -> AsyncMock:
    repo = create_autospec(IApplicationAnnotationRepository, instance=True)
    repo.find_starred_application_ids.return_value = set()

    async def create_note(input: CreateApplicationNoteInput) -> ApplicationNoteRecord:
        return make_note(
            application_id=input.application_id, author_id=input.author_id, content=input.content
        )

    repo.create_note.side_effect = create_note
    return repo


@pytest.fixture
def events() -> MagicMock:
    return create_autospec(EventBus, instance=True)


# ─── Entity ──────────────────────────────────────────────


class TestJobApplicationEntity:
    def test_defaults_to_applied(self) -> None:
        assert JobApplication(user_id="u", job_id="j").status == S.APPLIED

    def test_walks_the_full_forward_pipeline(self) -> None:
        app = make_application()
        for status in (S.SCREENING, S.SHORTLISTED, S.INTERVIEW, S.OFFER, S.HIRED):
            app.transition_to(status)
            assert app.status == status

    def test_allows_rejected_from_any_non_terminal_step(self) -> None:
        app = make_application(status=S.INTERVIEW)
        app.transition_to(S.REJECTED)
        assert app.status == S.REJECTED

    @pytest.mark.parametrize(
        ("start", "target"),
        [
            (S.APPLIED, S.INTERVIEW),  # skipping a stage
            (S.HIRED, S.SCREENING),  # out of a terminal status
            (S.SHORTLISTED, S.APPLIED),  # backwards
            (S.APPLIED, S.WITHDRAWN),  # withdrawal is candidate-driven, not a transition
        ],
    )
    def test_rejects_invalid_transitions(self, start: S, target: S) -> None:
        with pytest.raises(InvalidApplicationStatusTransitionException) as error:
            make_application(status=start).transition_to(target)
        assert str(error.value) == f"Cannot transition application status from {start} to {target}"

    def test_withdraws_from_a_non_terminal_status(self) -> None:
        app = make_application(status=S.SCREENING)
        app.withdraw()
        assert app.status == S.WITHDRAWN

    @pytest.mark.parametrize("status", [S.HIRED, S.REJECTED, S.WITHDRAWN])
    def test_cannot_withdraw_a_terminal_application(self, status: S) -> None:
        with pytest.raises(InvalidApplicationStatusTransitionException):
            make_application(status=status).withdraw()


# ─── ApplyJob ────────────────────────────────────────────


class TestApplyJobHandler:
    @pytest.fixture
    def handler(self, applications, jobs, cvs, events) -> ApplyJobHandler:
        return ApplyJobHandler(applications, jobs, cvs, events)

    @staticmethod
    def command(**overrides: Any) -> ApplyJobCommand:
        return ApplyJobCommand(
            "candidate-1", ApplyJobInput(job_id="job-1", cv_id="cv-1", **overrides)
        )

    async def test_saves_and_emits_job_applied(self, handler, applications, events) -> None:
        result = await handler.execute(self.command(cover_letter="Hire me"))
        saved: JobApplication = applications.save.await_args.args[0]
        assert (saved.user_id, saved.job_id, saved.cv_id, saved.cover_letter) == (
            "candidate-1",
            "job-1",
            "cv-1",
            "Hire me",
        )
        assert saved.status == S.APPLIED
        assert result.id == saved.id
        name, event = events.emit.call_args.args
        assert name == JOB_APPLIED_EVENT
        assert (event.application_id, event.user_id, event.recruiter_id, event.job_title) == (
            saved.id,
            "candidate-1",
            "recruiter-1",
            "Backend Developer",
        )

    async def test_job_not_found(self, handler, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(ReferencedJobNotFoundException) as error:
            await handler.execute(self.command())
        assert isinstance(error.value, EntityNotFoundException)
        assert error.value.message == 'Job with id "job-1" not found'

    async def test_cv_not_found(self, handler, cvs) -> None:
        cvs.find_by_id.return_value = None
        with pytest.raises(ReferencedCvNotFoundException):
            await handler.execute(self.command())

    async def test_a_missing_job_is_reported_before_a_missing_cv(self, handler, jobs, cvs) -> None:
        jobs.find_by_id.return_value = None
        cvs.find_by_id.return_value = None
        with pytest.raises(ReferencedJobNotFoundException):
            await handler.execute(self.command())

    @pytest.mark.parametrize(
        ("job", "cv", "error"),
        [
            ({"is_open": False}, {}, JobNotAcceptingApplicationsException),
            # Not open AND expired: "not accepting" wins, same order as NestJS.
            ({"is_open": False, "is_expired": True}, {}, JobNotAcceptingApplicationsException),
            ({"is_expired": True}, {}, JobPostingExpiredException),
            ({"is_deleted": True}, {}, JobPostingRemovedException),
            ({}, {"is_published": False}, CvNotPublishedException),
            ({}, {"is_deleted": True}, ReferencedCvDeletedException),
            ({}, {"user_id": "someone-else"}, CvOwnershipException),
        ],
    )
    async def test_business_rules(
        self, handler, applications, jobs, cvs, events, job, cv, error
    ) -> None:
        jobs.find_by_id.return_value = make_job(**job)
        cvs.find_by_id.return_value = make_cv(**cv)
        with pytest.raises(error):
            await handler.execute(self.command())
        applications.save.assert_not_called()
        events.emit.assert_not_called()

    async def test_already_applied(self, handler, applications) -> None:
        applications.find_by_user_id_and_job_id.return_value = make_application()
        with pytest.raises(AlreadyAppliedException) as error:
            await handler.execute(self.command())
        assert isinstance(error.value, DuplicateEntityException)
        assert error.value.message == "Application with this jobId already exists"
        applications.save.assert_not_called()

    async def test_unique_violation_race_becomes_already_applied(
        self, handler, applications, events
    ) -> None:
        orig = SimpleNamespace(
            sqlstate="23505", constraint_name="job_applications_userId_jobId_key"
        )
        applications.save.side_effect = IntegrityError("INSERT ...", {}, orig)  # type: ignore[arg-type]
        with pytest.raises(AlreadyAppliedException):
            await handler.execute(self.command())
        events.emit.assert_not_called()

    async def test_other_save_errors_are_rethrown(self, handler, applications) -> None:
        applications.save.side_effect = RuntimeError("DB is down")
        with pytest.raises(RuntimeError, match="DB is down"):
            await handler.execute(self.command())


# ─── UpdateApplicationStatus ─────────────────────────────


class TestUpdateApplicationStatusHandler:
    @pytest.fixture
    def handler(self, applications, jobs, events) -> UpdateApplicationStatusHandler:
        return UpdateApplicationStatusHandler(applications, jobs, events)

    async def test_application_not_found(self, handler, applications) -> None:
        applications.find_by_id.return_value = None
        with pytest.raises(JobApplicationNotFoundException):
            await handler.execute(
                UpdateApplicationStatusCommand("recruiter-1", "app-1", S.SCREENING)
            )

    async def test_rejects_a_recruiter_who_did_not_post_the_job(
        self, handler, applications
    ) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(UnauthorizedDomainException) as error:
            await handler.execute(UpdateApplicationStatusCommand("other", "app-1", S.SCREENING))
        assert error.value.code == "APPLICATION_STATUS_UPDATE_ACCESS_DENIED"
        applications.update_with_status_history.assert_not_called()

    async def test_persists_status_and_history_atomically_and_emits(
        self, handler, applications, events
    ) -> None:
        applications.find_by_id.return_value = make_application()
        result = await handler.execute(
            UpdateApplicationStatusCommand("recruiter-1", "app-1", S.SCREENING, "Looks promising")
        )
        applications.update.assert_not_called()
        app, history = applications.update_with_status_history.await_args.args
        assert (app.id, app.status) == ("app-1", S.SCREENING)
        assert history == CreateApplicationStatusHistoryInput(
            application_id="app-1",
            from_status=S.APPLIED,
            to_status=S.SCREENING,
            changed_by_id="recruiter-1",
            note="Looks promising",
        )
        name, event = events.emit.call_args.args
        assert name == APPLICATION_STATUS_CHANGED_EVENT
        assert (event.application_id, event.candidate_id, event.status) == (
            "app-1",
            "candidate-1",
            "SCREENING",
        )
        assert result.status == "SCREENING"

    async def test_invalid_transition_writes_nothing(self, handler, applications, events) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(InvalidApplicationStatusTransitionException):
            await handler.execute(UpdateApplicationStatusCommand("recruiter-1", "app-1", S.HIRED))
        applications.update_with_status_history.assert_not_called()
        events.emit.assert_not_called()


# ─── WithdrawApplication ─────────────────────────────────


class TestWithdrawApplicationHandler:
    @pytest.fixture
    def handler(self, applications, events) -> WithdrawApplicationHandler:
        return WithdrawApplicationHandler(applications, events)

    async def test_application_not_found(self, handler, applications) -> None:
        applications.find_by_id.return_value = None
        with pytest.raises(JobApplicationNotFoundException):
            await handler.execute(WithdrawApplicationCommand("candidate-1", "app-1"))

    async def test_rejects_someone_else(self, handler, applications) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(ApplicationOwnershipException):
            await handler.execute(WithdrawApplicationCommand("other", "app-1"))
        applications.update_with_status_history.assert_not_called()

    async def test_withdraws_with_history_and_emits(self, handler, applications, events) -> None:
        applications.find_by_id.return_value = make_application()
        result = await handler.execute(WithdrawApplicationCommand("candidate-1", "app-1"))
        applications.update.assert_not_called()
        _, history = applications.update_with_status_history.await_args.args
        assert history == CreateApplicationStatusHistoryInput(
            application_id="app-1",
            from_status=S.APPLIED,
            to_status=S.WITHDRAWN,
            changed_by_id="candidate-1",
            note=None,
        )
        assert result.status == "WITHDRAWN"
        events.emit.assert_called_once()
        name, event = events.emit.call_args.args
        assert name == APPLICATION_WITHDRAWN_EVENT
        assert (event.application_id, event.candidate_id, event.job_id) == (
            "app-1",
            "candidate-1",
            "job-1",
        )

    async def test_terminal_application_emits_nothing(self, handler, applications, events) -> None:
        applications.find_by_id.return_value = make_application(status=S.HIRED)
        with pytest.raises(InvalidApplicationStatusTransitionException):
            await handler.execute(WithdrawApplicationCommand("candidate-1", "app-1"))
        events.emit.assert_not_called()


# ─── Notes and star ──────────────────────────────────────


class TestAnnotationAccess:
    """Every notes/star handler goes through load_application_owned_by."""

    @pytest.fixture(
        params=["list", "add", "delete", "star"],
    )
    def run(self, request, applications, annotations, jobs):  # type: ignore[no-untyped-def]
        kind = request.param

        async def call(requester: str) -> Any:
            if kind == "list":
                h = ListApplicationNotesHandler(applications, annotations, jobs)
                return await h.execute(ListApplicationNotesQuery(requester, "app-1"))
            if kind == "add":
                h2 = AddApplicationNoteHandler(applications, annotations, jobs)
                return await h2.execute(AddApplicationNoteCommand(requester, "app-1", "Note"))
            if kind == "delete":
                h3 = DeleteApplicationNoteHandler(applications, annotations, jobs)
                return await h3.execute(DeleteApplicationNoteCommand(requester, "app-1", "note-1"))
            h4 = SetApplicationStarredHandler(applications, annotations, jobs)
            return await h4.execute(SetApplicationStarredCommand(requester, "app-1", True))

        return call

    async def test_refuses_the_candidate(self, run, applications) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(UnauthorizedDomainException) as error:
            await run("candidate-1")
        assert error.value.code == "APPLICATION_ANNOTATION_ACCESS_DENIED"
        assert error.value.message == (
            "Only the job poster can see or change this application's notes and star"
        )

    async def test_refuses_another_recruiter(self, run, applications) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(UnauthorizedDomainException):
            await run("other-recruiter")

    async def test_unknown_application(self, run, applications) -> None:
        applications.find_by_id.return_value = None
        with pytest.raises(JobApplicationNotFoundException):
            await run("recruiter-1")

    async def test_missing_job(self, run, applications, jobs) -> None:
        applications.find_by_id.return_value = make_application()
        jobs.find_by_id.return_value = None
        with pytest.raises(ReferencedJobNotFoundException):
            await run("recruiter-1")


class TestNotes:
    @pytest.fixture(autouse=True)
    def owned(self, applications) -> None:
        applications.find_by_id.return_value = make_application()

    async def test_lists_notes_in_repository_order(self, applications, annotations, jobs) -> None:
        annotations.find_notes.return_value = [make_note(id="n2"), make_note(id="n1")]
        result = await ListApplicationNotesHandler(applications, annotations, jobs).execute(
            ListApplicationNotesQuery("recruiter-1", "app-1")
        )
        assert [n.id for n in result] == ["n2", "n1"]
        assert list(result[0].model_dump(by_alias=True)) == [
            "id",
            "content",
            "authorId",
            "createdAt",
        ]

    async def test_stores_the_trimmed_note(self, applications, annotations, jobs) -> None:
        result = await AddApplicationNoteHandler(applications, annotations, jobs).execute(
            AddApplicationNoteCommand("recruiter-1", "app-1", "  Strong on NestJS \n")
        )
        annotations.create_note.assert_awaited_once_with(
            CreateApplicationNoteInput(
                application_id="app-1", author_id="recruiter-1", content="Strong on NestJS"
            )
        )
        assert result.content == "Strong on NestJS"

    async def test_refuses_whitespace_only(self, applications, annotations, jobs) -> None:
        with pytest.raises(ApplicationNoteInvalidException, match="A note cannot be empty"):
            await AddApplicationNoteHandler(applications, annotations, jobs).execute(
                AddApplicationNoteCommand("recruiter-1", "app-1", " \t\n ")
            )
        annotations.create_note.assert_not_called()

    async def test_length_limit(self, applications, annotations, jobs) -> None:
        handler = AddApplicationNoteHandler(applications, annotations, jobs)
        await handler.execute(
            AddApplicationNoteCommand("recruiter-1", "app-1", "x" * APPLICATION_NOTE_MAX_LENGTH)
        )
        with pytest.raises(ApplicationNoteInvalidException) as error:
            await handler.execute(
                AddApplicationNoteCommand(
                    "recruiter-1", "app-1", "x" * (APPLICATION_NOTE_MAX_LENGTH + 1)
                )
            )
        assert str(error.value) == "A note cannot be longer than 2000 characters"

    async def test_limit_is_measured_after_trimming(self, applications, annotations, jobs) -> None:
        content = "   " + "x" * APPLICATION_NOTE_MAX_LENGTH + "   "
        await AddApplicationNoteHandler(applications, annotations, jobs).execute(
            AddApplicationNoteCommand("recruiter-1", "app-1", content)
        )
        annotations.create_note.assert_awaited_once()

    async def test_limit_counts_utf16_units_like_js(self, applications, annotations, jobs) -> None:
        # An emoji is 2 UTF-16 code units: 1000 of them is exactly 2000.
        handler = AddApplicationNoteHandler(applications, annotations, jobs)
        await handler.execute(AddApplicationNoteCommand("recruiter-1", "app-1", "😀" * 1000))
        with pytest.raises(ApplicationNoteInvalidException):
            await handler.execute(AddApplicationNoteCommand("recruiter-1", "app-1", "😀" * 1001))

    async def test_deletes_a_note_on_the_application(self, applications, annotations, jobs) -> None:
        annotations.find_note.return_value = make_note()
        await DeleteApplicationNoteHandler(applications, annotations, jobs).execute(
            DeleteApplicationNoteCommand("recruiter-1", "app-1", "note-1")
        )
        annotations.delete_note.assert_awaited_once_with("note-1")

    async def test_refuses_a_note_of_another_application(
        self, applications, annotations, jobs
    ) -> None:
        annotations.find_note.return_value = make_note(application_id="app-2")
        with pytest.raises(ApplicationNoteNotFoundException):
            await DeleteApplicationNoteHandler(applications, annotations, jobs).execute(
                DeleteApplicationNoteCommand("recruiter-1", "app-1", "note-1")
            )
        annotations.delete_note.assert_not_called()

    async def test_missing_note(self, applications, annotations, jobs) -> None:
        annotations.find_note.return_value = None
        with pytest.raises(ApplicationNoteNotFoundException):
            await DeleteApplicationNoteHandler(applications, annotations, jobs).execute(
                DeleteApplicationNoteCommand("recruiter-1", "app-1", "note-1")
            )

    async def test_can_delete_a_note_whose_author_is_gone(
        self, applications, annotations, jobs
    ) -> None:
        annotations.find_note.return_value = make_note(author_id=None)
        await DeleteApplicationNoteHandler(applications, annotations, jobs).execute(
            DeleteApplicationNoteCommand("recruiter-1", "app-1", "note-1")
        )
        annotations.delete_note.assert_awaited_once_with("note-1")


class TestStar:
    @pytest.fixture(autouse=True)
    def owned(self, applications) -> None:
        applications.find_by_id.return_value = make_application()

    async def test_stars_with_the_current_time(self, applications, annotations, jobs) -> None:
        result = await SetApplicationStarredHandler(applications, annotations, jobs).execute(
            SetApplicationStarredCommand("recruiter-1", "app-1", True)
        )
        application_id, starred_at = annotations.set_starred.await_args.args
        assert application_id == "app-1"
        assert isinstance(starred_at, datetime)
        assert result.model_dump(by_alias=True) == {"isStarred": True}

    async def test_unstars_by_clearing_the_time(self, applications, annotations, jobs) -> None:
        result = await SetApplicationStarredHandler(applications, annotations, jobs).execute(
            SetApplicationStarredCommand("recruiter-1", "app-1", False)
        )
        annotations.set_starred.assert_awaited_once_with("app-1", None)
        assert result.is_starred is False

    async def test_never_touches_the_application_itself(
        self, applications, annotations, jobs
    ) -> None:
        await SetApplicationStarredHandler(applications, annotations, jobs).execute(
            SetApplicationStarredCommand("recruiter-1", "app-1", True)
        )
        applications.update.assert_not_called()
        applications.update_with_status_history.assert_not_called()


# ─── Queries ─────────────────────────────────────────────


class TestListMyApplications:
    async def test_skip_take_from_page_limit(self, applications) -> None:
        applications.find_all_by_user_id.return_value = PaginatedApplications(
            [make_application()], 21
        )
        result = await ListMyApplicationsHandler(applications).execute(
            ListMyApplicationsQuery("candidate-1", 3, 10)
        )
        applications.find_all_by_user_id.assert_awaited_once_with("candidate-1", skip=20, take=10)
        assert (result.total, result.page, result.limit) == (21, 3, 10)
        assert [a.id for a in result.applications] == ["app-1"]
        # Candidate-facing: no candidate summary, no star.
        assert "candidate" not in result.applications[0].model_dump(exclude_unset=True)

    async def test_invalid_page_falls_back_to_one(self, applications) -> None:
        applications.find_all_by_user_id.return_value = PaginatedApplications([], 0)
        result = await ListMyApplicationsHandler(applications).execute(
            ListMyApplicationsQuery("candidate-1", 0, 10)
        )
        applications.find_all_by_user_id.assert_awaited_once_with("candidate-1", skip=0, take=10)
        assert result.page == 1


class TestListApplicationsByJob:
    @pytest.fixture
    def handler(self, applications, jobs, users, annotations) -> ListApplicationsByJobHandler:
        return ListApplicationsByJobHandler(applications, jobs, users, annotations)

    async def test_job_not_found(self, handler, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(ReferencedJobNotFoundException):
            await handler.execute(ListApplicationsByJobQuery("recruiter-1", "job-1"))

    async def test_rejects_a_non_owner_without_looking_up_stars(self, handler, annotations) -> None:
        with pytest.raises(UnauthorizedDomainException) as error:
            await handler.execute(ListApplicationsByJobQuery("other", "job-1"))
        assert error.value.code == "APPLICATION_LIST_ACCESS_DENIED"
        annotations.find_starred_application_ids.assert_not_called()

    async def test_passes_normalized_paging(self, handler, applications) -> None:
        applications.find_all_by_job_id.return_value = PaginatedApplications([], 0)
        result = await handler.execute(ListApplicationsByJobQuery("recruiter-1", "job-1", 2, 5))
        applications.find_all_by_job_id.assert_awaited_once_with("job-1", skip=5, take=5)
        assert (result.page, result.limit) == (2, 5)

    async def test_attaches_candidates_and_stars_in_batched_lookups(
        self, handler, applications, users, annotations
    ) -> None:
        applications.find_all_by_job_id.return_value = PaginatedApplications(
            [
                make_application(id="app-1", user_id="c-1"),
                make_application(id="app-2", user_id="c-2"),
            ],
            2,
        )
        users.find_many_by_ids.return_value = {
            "c-1": ApplicationUserLookupResult(id="c-1", full_name="An Nguyen", avatar_url=None)
        }
        annotations.find_starred_application_ids.return_value = {"app-2"}

        result = await handler.execute(ListApplicationsByJobQuery("recruiter-1", "job-1"))

        users.find_many_by_ids.assert_awaited_once_with(["c-1", "c-2"])
        annotations.find_starred_application_ids.assert_awaited_once_with(["app-1", "app-2"])
        first, second = (
            a.model_dump(by_alias=True, exclude_unset=True) for a in result.applications
        )
        assert first["candidate"] == {"id": "c-1", "fullName": "An Nguyen", "avatarUrl": None}
        assert first["isStarred"] is False
        # A candidate the lookup didn't find: no "candidate" key at all.
        assert "candidate" not in second
        assert second["isStarred"] is True
        assert list(first) == [
            "id",
            "status",
            "coverLetter",
            "userId",
            "jobId",
            "cvId",
            "createdAt",
            "updatedAt",
            "candidate",
            "isStarred",
        ]


class TestGetJobStats:
    async def test_counts_every_status(self, applications, jobs) -> None:
        jobs.find_by_id.return_value = make_job(view_count=42)
        applications.count_by_job_id_grouped_by_status.return_value = {
            "APPLIED": 3,
            "INTERVIEW": 2,
            "REJECTED": 1,
        }
        result = await GetJobStatsHandler(applications, jobs).execute(
            GetJobStatsQuery("recruiter-1", "job-1")
        )
        assert result.model_dump(by_alias=True) == {
            "jobId": "job-1",
            "viewCount": 42,
            "totalApplications": 6,
            "applied": 3,
            "screening": 0,
            "shortlisted": 0,
            "interview": 2,
            "offer": 0,
            "hired": 0,
            "rejected": 1,
            "withdrawn": 0,
        }

    async def test_owner_only(self, applications, jobs) -> None:
        with pytest.raises(UnauthorizedDomainException) as error:
            await GetJobStatsHandler(applications, jobs).execute(GetJobStatsQuery("other", "job-1"))
        assert error.value.code == "APPLICATION_STATS_ACCESS_DENIED"
        applications.count_by_job_id_grouped_by_status.assert_not_called()


class TestGetApplicationStatusHistory:
    @pytest.fixture
    def history(self) -> AsyncMock:
        repo = create_autospec(IApplicationStatusHistoryRepository, instance=True)
        repo.find_by_application_id.return_value = [
            ApplicationStatusHistoryEntry(
                id="h-1",
                from_status=None,
                to_status=S.APPLIED,
                note=None,
                changed_by_id="candidate-1",
                created_at=datetime(2026, 1, 1),
            ),
            ApplicationStatusHistoryEntry(
                id="h-2",
                from_status=S.APPLIED,
                to_status=S.SCREENING,
                note="Looks promising",
                changed_by_id="recruiter-1",
                created_at=datetime(2026, 1, 2),
            ),
        ]
        return repo

    async def test_application_not_found(self, applications, history, jobs) -> None:
        applications.find_by_id.return_value = None
        with pytest.raises(JobApplicationNotFoundException):
            await GetApplicationStatusHistoryHandler(applications, history, jobs).execute(
                GetApplicationStatusHistoryQuery("candidate-1", "app-1")
            )

    async def test_denies_anyone_else(self, applications, history, jobs) -> None:
        applications.find_by_id.return_value = make_application()
        with pytest.raises(ApplicationHistoryViewNotAllowedException):
            await GetApplicationStatusHistoryHandler(applications, history, jobs).execute(
                GetApplicationStatusHistoryQuery("stranger", "app-1")
            )
        history.find_by_application_id.assert_not_called()

    @pytest.mark.parametrize("requester", ["candidate-1", "recruiter-1"])
    async def test_candidate_and_job_owner_can_view(
        self, applications, history, jobs, requester
    ) -> None:
        applications.find_by_id.return_value = make_application()
        result = await GetApplicationStatusHistoryHandler(applications, history, jobs).execute(
            GetApplicationStatusHistoryQuery(requester, "app-1")
        )
        assert [(r.from_status, r.to_status) for r in result] == [
            (None, "APPLIED"),
            ("APPLIED", "SCREENING"),
        ]
