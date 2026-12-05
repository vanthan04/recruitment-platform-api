"""Port of the job command specs (create/update/delete/close/reopen)."""

from __future__ import annotations

from unittest.mock import ANY, AsyncMock, create_autospec

import pytest

from app.common.domain.unset import UNSET
from app.common.exceptions.domain_exception import UnauthorizedDomainException
from app.modules.job.application.commands.close_expired_jobs_command import (
    CloseExpiredJobsCommand,
    CloseExpiredJobsHandler,
)
from app.modules.job.application.commands.close_job_command import (
    CloseJobCommand,
    CloseJobHandler,
)
from app.modules.job.application.commands.create_job_command import (
    CreateJobCommand,
    CreateJobHandler,
    CreateJobInput,
)
from app.modules.job.application.commands.delete_job_command import (
    DeleteJobCommand,
    DeleteJobHandler,
)
from app.modules.job.application.commands.reopen_job_command import (
    ReopenJobCommand,
    ReopenJobHandler,
)
from app.modules.job.application.commands.update_job_command import (
    UpdateJobCommand,
    UpdateJobHandler,
    UpdateJobInput,
)
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.skill_lookup_port import (
    ISkillLookupPort,
    JobSkillSummary,
)
from app.modules.job.application.ports.user_lookup_port import IUserLookupPort
from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.exceptions.job_exceptions import (
    CompanyProfileRequiredException,
    JobAlreadyClosedException,
    JobCategoryNotFoundException,
    JobNotClosedException,
    JobNotFoundException,
    JobSkillNotFoundException,
)
from app.modules.job.domain.repositories.job_repository import IJobRepository
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_status import JobStatus
from app.modules.job.domain.value_objects.work_mode import WorkMode

REACT = {"skill-1": JobSkillSummary(id="skill-1", name="React", slug="react")}


def make_job(**overrides: object) -> Job:
    fields: dict[str, object] = {
        "id": "job-1",
        "title": "Backend Developer",
        "description": "Build things",
        "company_id": "company-1",
        "location": "Ho Chi Minh City",
        "posted_by_id": "recruiter-1",
    }
    fields.update(overrides)
    return Job(**fields)  # type: ignore[arg-type]


async def _echo(job: Job, skill_ids: list[str] | None = None) -> Job:
    return job


@pytest.fixture
def jobs() -> AsyncMock:
    repo = create_autospec(IJobRepository, instance=True)
    repo.save.side_effect = _echo
    repo.update.side_effect = _echo
    return repo


@pytest.fixture
def users() -> AsyncMock:
    return create_autospec(IUserLookupPort, instance=True)


@pytest.fixture
def categories() -> AsyncMock:
    return create_autospec(ICategoryLookupPort, instance=True)


@pytest.fixture
def skills() -> AsyncMock:
    return create_autospec(ISkillLookupPort, instance=True)


def base_input(**overrides: object) -> CreateJobInput:
    return CreateJobInput(
        title="Backend Developer",
        description="Build things",
        location="Ho Chi Minh City",
        **overrides,  # type: ignore[arg-type]
    )


class TestCreateJobHandler:
    @pytest.fixture
    def handler(self, jobs, users, categories, skills) -> CreateJobHandler:
        return CreateJobHandler(jobs, users, categories, skills)

    async def test_requires_a_company_profile(self, handler, jobs, users) -> None:
        users.get_recruiter_company_id.return_value = None
        with pytest.raises(CompanyProfileRequiredException):
            await handler.execute(CreateJobCommand("recruiter-1", base_input()))
        jobs.save.assert_not_called()

    async def test_rejects_an_unknown_category(self, handler, jobs, users, categories) -> None:
        users.get_recruiter_company_id.return_value = "company-1"
        categories.exists.return_value = False
        with pytest.raises(JobCategoryNotFoundException):
            await handler.execute(
                CreateJobCommand("recruiter-1", base_input(category_id="cat-missing"))
            )
        jobs.save.assert_not_called()

    async def test_lists_exactly_the_missing_skill_ids(self, handler, jobs, users, skills) -> None:
        users.get_recruiter_company_id.return_value = "company-1"
        skills.find_many_by_ids.return_value = REACT
        with pytest.raises(JobSkillNotFoundException) as error:
            await handler.execute(
                CreateJobCommand("recruiter-1", base_input(skill_ids=["skill-1", "skill-missing"]))
            )
        assert "skill-missing" in str(error.value)
        assert "skill-1," not in str(error.value)
        jobs.save.assert_not_called()

    async def test_creates_open_job_with_deduped_skills_and_defaults(
        self, handler, jobs, users, skills
    ) -> None:
        users.get_recruiter_company_id.return_value = "company-1"
        skills.find_many_by_ids.return_value = REACT

        result = await handler.execute(
            CreateJobCommand("recruiter-1", base_input(skill_ids=["skill-1", "skill-1"]))
        )

        jobs.save.assert_awaited_once_with(ANY, ["skill-1"])
        saved: Job = jobs.save.await_args.args[0]
        assert saved.company_id == "company-1"
        assert saved.posted_by_id == "recruiter-1"
        assert saved.status == JobStatus.OPEN
        assert saved.employment_type == EmploymentType.FULL_TIME
        assert saved.work_mode == WorkMode.ONSITE
        assert saved.salary.currency == "VND"
        assert result.status == JobStatus.OPEN

    async def test_no_skills_leaves_skill_tags_alone(self, handler, jobs, users, skills) -> None:
        users.get_recruiter_company_id.return_value = "company-1"
        await handler.execute(CreateJobCommand("recruiter-1", base_input()))
        jobs.save.assert_awaited_once_with(ANY, None)
        skills.find_many_by_ids.assert_not_called()


class TestUpdateJobHandler:
    @pytest.fixture
    def handler(self, jobs, categories, skills) -> UpdateJobHandler:
        return UpdateJobHandler(jobs, categories, skills)

    async def test_job_not_found(self, handler, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(JobNotFoundException):
            await handler.execute(UpdateJobCommand("recruiter-1", "job-1", UpdateJobInput()))

    async def test_rejects_a_recruiter_who_did_not_post_the_job(self, handler, jobs) -> None:
        jobs.find_by_id.return_value = make_job()
        with pytest.raises(UnauthorizedDomainException):
            await handler.execute(
                UpdateJobCommand(
                    "some-other-recruiter", "job-1", UpdateJobInput(title="Hijacked title")
                )
            )
        jobs.update.assert_not_called()

    async def test_rejects_an_unknown_category(self, handler, jobs, categories) -> None:
        jobs.find_by_id.return_value = make_job()
        categories.exists.return_value = False
        with pytest.raises(JobCategoryNotFoundException):
            await handler.execute(
                UpdateJobCommand("recruiter-1", "job-1", UpdateJobInput(category_id="cat-missing"))
            )
        jobs.update.assert_not_called()

    async def test_rejects_an_unknown_skill(self, handler, jobs, skills) -> None:
        jobs.find_by_id.return_value = make_job()
        skills.find_many_by_ids.return_value = {}
        with pytest.raises(JobSkillNotFoundException):
            await handler.execute(
                UpdateJobCommand(
                    "recruiter-1", "job-1", UpdateJobInput(skill_ids=["skill-missing"])
                )
            )
        jobs.update.assert_not_called()

    async def test_updates_details_and_passes_deduped_skills(self, handler, jobs, skills) -> None:
        jobs.find_by_id.return_value = make_job()
        skills.find_many_by_ids.return_value = REACT

        result = await handler.execute(
            UpdateJobCommand(
                "recruiter-1",
                "job-1",
                UpdateJobInput(title="Senior Backend Developer", skill_ids=["skill-1", "skill-1"]),
            )
        )

        jobs.update.assert_awaited_once_with(ANY, ["skill-1"])
        updated: Job = jobs.update.await_args.args[0]
        assert (updated.id, updated.title) == ("job-1", "Senior Backend Developer")
        assert result.title == "Senior Backend Developer"

    async def test_leaves_skills_untouched_when_not_sent(self, handler, jobs, skills) -> None:
        jobs.find_by_id.return_value = make_job()
        await handler.execute(
            UpdateJobCommand("recruiter-1", "job-1", UpdateJobInput(title="New title"))
        )
        jobs.update.assert_awaited_once_with(ANY, None)
        skills.find_many_by_ids.assert_not_called()

    async def test_explicit_null_skills_clears_the_tags(self, handler, jobs) -> None:
        jobs.find_by_id.return_value = make_job()
        await handler.execute(
            UpdateJobCommand("recruiter-1", "job-1", UpdateJobInput(skill_ids=None))
        )
        jobs.update.assert_awaited_once_with(ANY, [])

    async def test_patch_does_not_reset_create_defaults(self, handler, jobs) -> None:
        # Deliberate fix over the NestJS PartialType(CreateJobDto) behaviour.
        jobs.find_by_id.return_value = make_job(
            employment_type=EmploymentType.PART_TIME, work_mode=WorkMode.REMOTE
        )
        await handler.execute(
            UpdateJobCommand("recruiter-1", "job-1", UpdateJobInput(title="New title"))
        )
        updated: Job = jobs.update.await_args.args[0]
        assert updated.employment_type == EmploymentType.PART_TIME
        assert updated.work_mode == WorkMode.REMOTE
        assert UpdateJobInput().skill_ids is UNSET


class TestDeleteJobHandler:
    async def test_job_not_found(self, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(JobNotFoundException):
            await DeleteJobHandler(jobs).execute(DeleteJobCommand("recruiter-1", "job-1"))
        jobs.update.assert_not_called()

    async def test_rejects_a_recruiter_who_did_not_post_the_job(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job()
        with pytest.raises(UnauthorizedDomainException):
            await DeleteJobHandler(jobs).execute(DeleteJobCommand("some-other-recruiter", "job-1"))
        jobs.update.assert_not_called()

    async def test_soft_deletes_and_persists_via_update(self, jobs) -> None:
        job = make_job()
        jobs.find_by_id.return_value = job
        await DeleteJobHandler(jobs).execute(DeleteJobCommand("recruiter-1", "job-1"))
        jobs.update.assert_awaited_once_with(job)
        assert job.deleted_at is not None
        assert job.is_deleted is True


class TestCloseJobHandler:
    async def test_job_not_found(self, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(JobNotFoundException):
            await CloseJobHandler(jobs).execute(CloseJobCommand("recruiter-1", "job-1"))

    async def test_rejects_a_recruiter_who_did_not_post_the_job(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.OPEN)
        with pytest.raises(UnauthorizedDomainException):
            await CloseJobHandler(jobs).execute(CloseJobCommand("some-other-recruiter", "job-1"))
        jobs.update.assert_not_called()

    async def test_already_closed(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.CLOSED)
        with pytest.raises(JobAlreadyClosedException):
            await CloseJobHandler(jobs).execute(CloseJobCommand("recruiter-1", "job-1"))
        jobs.update.assert_not_called()

    async def test_closes_an_open_job(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.OPEN)
        result = await CloseJobHandler(jobs).execute(CloseJobCommand("recruiter-1", "job-1"))
        updated: Job = jobs.update.await_args.args[0]
        assert (updated.id, updated.status) == ("job-1", JobStatus.CLOSED)
        assert result.status == JobStatus.CLOSED


class TestReopenJobHandler:
    async def test_job_not_found(self, jobs) -> None:
        jobs.find_by_id.return_value = None
        with pytest.raises(JobNotFoundException):
            await ReopenJobHandler(jobs).execute(ReopenJobCommand("recruiter-1", "job-1"))

    async def test_rejects_a_recruiter_who_did_not_post_the_job(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.CLOSED)
        with pytest.raises(UnauthorizedDomainException):
            await ReopenJobHandler(jobs).execute(ReopenJobCommand("some-other-recruiter", "job-1"))
        jobs.update.assert_not_called()

    async def test_not_closed(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.OPEN)
        with pytest.raises(JobNotClosedException):
            await ReopenJobHandler(jobs).execute(ReopenJobCommand("recruiter-1", "job-1"))
        jobs.update.assert_not_called()

    async def test_reopens_a_closed_job(self, jobs) -> None:
        jobs.find_by_id.return_value = make_job(status=JobStatus.CLOSED)
        result = await ReopenJobHandler(jobs).execute(ReopenJobCommand("recruiter-1", "job-1"))
        updated: Job = jobs.update.await_args.args[0]
        assert (updated.id, updated.status) == ("job-1", JobStatus.OPEN)
        assert result.status == JobStatus.OPEN


class TestCloseExpiredJobsHandler:
    async def test_closes_every_expired_open_job(self, jobs) -> None:
        expired = [make_job(id="a", status=JobStatus.OPEN), make_job(id="b", status=JobStatus.OPEN)]
        jobs.find_expired_open_jobs.return_value = expired
        await CloseExpiredJobsHandler(jobs).execute(CloseExpiredJobsCommand())
        assert jobs.update.await_count == 2
        assert all(job.status == JobStatus.CLOSED for job in expired)
