"""Interview-module domain exceptions: each carries a module-specific ``code``
while staying an instance of the shared category, so the global exception
handler still resolves the right HTTP status."""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class InterviewNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("InterviewSchedule", id, "INTERVIEW_NOT_FOUND")


class InterviewApplicationNotFoundException(EntityNotFoundException):
    """The JobApplication an interview/scheduling request refers to."""

    def __init__(self, id: str | None = None) -> None:
        super().__init__("Application", id, "INTERVIEW_APPLICATION_NOT_FOUND")


class InterviewJobNotFoundException(EntityNotFoundException):
    """The Job the referenced application belongs to."""

    def __init__(self, id: str | None = None) -> None:
        super().__init__("Job", id, "INTERVIEW_JOB_NOT_FOUND")


class InterviewViewNotAllowedException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__(
            "You are not allowed to view interviews for this application",
            "INTERVIEW_VIEW_NOT_ALLOWED",
        )


class InterviewAlreadyCancelledException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Interview is already cancelled", "INTERVIEW_ALREADY_CANCELLED")


class CannotRescheduleCancelledInterviewException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Cannot reschedule a cancelled interview", "INTERVIEW_CANNOT_RESCHEDULE_CANCELLED"
        )


class InterviewTimeInPastException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Interview time must be in the future", "INTERVIEW_TIME_IN_PAST")


class InterviewNotActionableException(BusinessRuleViolationException):
    def __init__(self, action: str) -> None:
        super().__init__(f"Only scheduled interviews can be {action}", "INTERVIEW_NOT_ACTIONABLE")


class InterviewLocationOrMeetingLinkRequiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Either location, meetingLink or the in-platform video room must be provided",
            "INTERVIEW_LOCATION_OR_LINK_REQUIRED",
        )


class InterviewAlreadyScheduledException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This application already has an active interview — cancel it before "
            "scheduling a new one",
            "INTERVIEW_ALREADY_SCHEDULED",
        )


class InterviewApplicationNotInterviewableException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This application has already reached a final status (hired, rejected, or "
            "withdrawn) and can no longer have interviews scheduled or changed",
            "INTERVIEW_APPLICATION_NOT_INTERVIEWABLE",
        )


class InterviewAccessNotAllowedException(UnauthorizedDomainException):
    """The requester is neither the candidate nor the job-owning recruiter."""

    def __init__(self) -> None:
        super().__init__(
            "You are not a participant of this interview", "INTERVIEW_ACCESS_NOT_ALLOWED"
        )


class InterviewSessionNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("InterviewSession", id, "INTERVIEW_SESSION_NOT_FOUND")


class InterviewSessionAlreadyOpenException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This interview already has a session in progress — end it before starting another",
            "INTERVIEW_SESSION_ALREADY_OPEN",
        )


class InterviewSessionAlreadyEndedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This interview session has already ended", "INTERVIEW_SESSION_ALREADY_ENDED"
        )


class InterviewRoomNotEnabledException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This interview does not use the platform video room", "INTERVIEW_ROOM_NOT_ENABLED"
        )


class InterviewSessionNotOpenException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Start the interview session before joining the room", "INTERVIEW_SESSION_NOT_OPEN"
        )


class InterviewMonitoringNotAllowedException(UnauthorizedDomainException):
    """Only the candidate can turn on monitoring of their own webcam."""

    def __init__(self) -> None:
        super().__init__(
            "Only the candidate can start AI monitoring of their own camera",
            "INTERVIEW_MONITORING_NOT_ALLOWED",
        )
