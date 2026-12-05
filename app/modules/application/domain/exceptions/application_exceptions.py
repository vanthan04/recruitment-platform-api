"""Application-module (job applications) domain exceptions.

The Job/CV business-rule checks below intentionally duplicate the equivalent
exceptions of the job/cv modules: this module only sees those aggregates
through read-only lookup-port results, never their domain entities, so it
cannot reuse their exception classes without crossing the module boundary.
"""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    DuplicateEntityException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class JobApplicationNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Application", id, "APPLICATION_NOT_FOUND")


class ReferencedJobNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Job", id, "APPLICATION_JOB_NOT_FOUND")


class ReferencedCvNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("CV", id, "APPLICATION_CV_NOT_FOUND")


class JobNotAcceptingApplicationsException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This job is not currently accepting applications", "APPLICATION_JOB_NOT_ACCEPTING"
        )


class JobPostingExpiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("This job posting has expired", "APPLICATION_JOB_EXPIRED")


class JobPostingRemovedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("This job posting has been removed", "APPLICATION_JOB_REMOVED")


class CvNotPublishedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Only published CVs can be used for job applications", "APPLICATION_CV_NOT_PUBLISHED"
        )


class ReferencedCvDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Deleted CVs cannot be used for job applications", "APPLICATION_CV_DELETED"
        )


class CvOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this CV", "APPLICATION_CV_NOT_OWNER")


class AlreadyAppliedException(DuplicateEntityException):
    def __init__(self) -> None:
        super().__init__("Application", "jobId", "APPLICATION_ALREADY_APPLIED")


class ApplicationOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this application", "APPLICATION_NOT_OWNER")


class InvalidApplicationStatusTransitionException(BusinessRuleViolationException):
    def __init__(self, from_status: str, to_status: str) -> None:
        super().__init__(
            f"Cannot transition application status from {from_status} to {to_status}",
            "APPLICATION_INVALID_STATUS_TRANSITION",
        )


class ApplicationHistoryViewNotAllowedException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__(
            "You are not allowed to view the status history for this application",
            "APPLICATION_HISTORY_VIEW_NOT_ALLOWED",
        )


class ApplicationNoteNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Application note", id, "APPLICATION_NOTE_NOT_FOUND")


class ApplicationNoteInvalidException(BusinessRuleViolationException):
    def __init__(self, reason: str) -> None:
        super().__init__(reason, "APPLICATION_NOTE_INVALID")
