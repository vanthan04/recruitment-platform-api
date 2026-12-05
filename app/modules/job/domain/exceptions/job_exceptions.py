"""Job-module domain exceptions: module-specific codes on top of the shared categories."""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class JobNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Job", id, "JOB_NOT_FOUND")


class JobCategoryNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Category", id, "JOB_CATEGORY_NOT_FOUND")


class JobSkillNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Skill", id, "JOB_SKILL_NOT_FOUND")


class CompanyProfileRequiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "You must create a company profile before posting a job",
            "JOB_COMPANY_PROFILE_REQUIRED",
        )


class JobAlreadyOpenException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Job is already open", "JOB_ALREADY_OPEN")


class JobAlreadyClosedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Job is already closed", "JOB_ALREADY_CLOSED")


class JobNotClosedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Only closed jobs can be reopened", "JOB_NOT_CLOSED")


class JobAlreadyDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Job is already deleted", "JOB_ALREADY_DELETED")


class JobOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this job posting", "JOB_NOT_OWNER")


class JobNotAcceptingApplicationsException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This job is not currently accepting applications", "JOB_NOT_ACCEPTING_APPLICATIONS"
        )


class JobExpiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("This job posting has expired", "JOB_EXPIRED")


class JobRemovedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("This job posting has been removed", "JOB_REMOVED")


class InvalidSalaryRangeException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Minimum salary cannot be greater than maximum salary", "JOB_INVALID_SALARY_RANGE"
        )
