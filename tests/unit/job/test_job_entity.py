"""Port of job.entity.spec.ts, plus the update_details semantics."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.common.domain.unset import UNSET
from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    UnauthorizedDomainException,
)
from app.modules.job.domain.entities.job import Job, JobDetailsUpdate
from app.modules.job.domain.exceptions.job_exceptions import InvalidSalaryRangeException
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_status import JobStatus
from app.modules.job.domain.value_objects.salary_range import SalaryRange


def make_job(**overrides: object) -> Job:
    fields: dict[str, object] = {
        "title": "Backend Developer",
        "description": "Build APIs",
        "company_id": "company-1",
        "location": "Remote",
        "salary": SalaryRange(None, None),
        "requirements": [],
        "benefits": [],
        "expires_at": None,
        "posted_by_id": "recruiter-1",
    }
    fields.update(overrides)
    return Job(**fields)  # type: ignore[arg-type]


class TestOpenCloseReopen:
    def test_starts_as_draft_and_can_be_opened(self) -> None:
        job = make_job()
        assert job.status == JobStatus.DRAFT
        job.open()
        assert job.status == JobStatus.OPEN

    def test_throws_when_opening_an_already_open_job(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_job(status=JobStatus.OPEN).open()

    def test_closes_an_open_job(self) -> None:
        job = make_job(status=JobStatus.OPEN)
        job.close()
        assert job.status == JobStatus.CLOSED

    def test_throws_when_closing_an_already_closed_job(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_job(status=JobStatus.CLOSED).close()

    def test_reopens_a_closed_job(self) -> None:
        job = make_job(status=JobStatus.CLOSED)
        job.reopen()
        assert job.status == JobStatus.OPEN

    def test_throws_when_reopening_a_job_that_is_not_closed(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_job(status=JobStatus.DRAFT).reopen()


class TestEnsureOwner:
    def test_does_not_throw_for_the_owning_recruiter(self) -> None:
        make_job(posted_by_id="recruiter-1").ensure_owner("recruiter-1")

    def test_throws_for_a_different_recruiter(self) -> None:
        with pytest.raises(UnauthorizedDomainException):
            make_job(posted_by_id="recruiter-1").ensure_owner("recruiter-2")


class TestExpiry:
    def test_not_expired_when_expires_at_is_none(self) -> None:
        assert make_job(expires_at=None).is_expired is False

    def test_expired_when_expires_at_is_in_the_past(self) -> None:
        assert make_job(expires_at=datetime(2000, 1, 1)).is_expired is True

    def test_open_only_when_open_not_expired_and_not_deleted(self) -> None:
        job = make_job(status=JobStatus.OPEN, expires_at=datetime(2999, 1, 1))
        assert job.is_open is True

    def test_not_open_when_expired_even_if_status_is_open(self) -> None:
        job = make_job(status=JobStatus.OPEN, expires_at=datetime(2000, 1, 1))
        assert job.is_open is False


class TestSoftDelete:
    def test_marks_the_job_deleted_and_closes_it(self) -> None:
        job = make_job(status=JobStatus.OPEN)
        job.soft_delete()
        assert job.is_deleted is True
        assert job.status == JobStatus.CLOSED

    def test_throws_when_deleting_an_already_deleted_job(self) -> None:
        job = make_job()
        job.soft_delete()
        with pytest.raises(BusinessRuleViolationException):
            job.soft_delete()


class TestUpdateDetails:
    def test_unset_fields_are_left_untouched(self) -> None:
        job = make_job(address="District 1", employment_type=EmploymentType.PART_TIME)
        job.update_details(JobDetailsUpdate(title="New title"))
        assert job.title == "New title"
        assert job.address == "District 1"
        assert job.employment_type == EmploymentType.PART_TIME

    def test_empty_required_fields_never_blank_the_job(self) -> None:
        job = make_job()
        job.update_details(JobDetailsUpdate(title="", description=None))
        assert job.title == "Backend Developer"
        assert job.description == "Build APIs"

    def test_explicit_null_clears_a_nullable_field(self) -> None:
        job = make_job(address="District 1")
        job.update_details(JobDetailsUpdate(address=None))
        assert job.address is None

    def test_null_list_becomes_empty_list(self) -> None:
        job = make_job(requirements=["Python"])
        job.update_details(JobDetailsUpdate(requirements=None))
        assert job.requirements == []

    def test_salary_null_keeps_the_current_value(self) -> None:
        job = make_job(salary=SalaryRange(1000, 2000, "USD"))
        job.update_details(JobDetailsUpdate(salary_min=None, salary_max=3000))
        assert (job.salary.min, job.salary.max, job.salary.currency) == (1000, 3000, "USD")

    def test_salary_range_is_validated(self) -> None:
        job = make_job(salary=SalaryRange(1000, 2000))
        with pytest.raises(InvalidSalaryRangeException):
            job.update_details(JobDetailsUpdate(salary_min=5000))

    def test_unset_is_the_default(self) -> None:
        assert JobDetailsUpdate().title is UNSET
