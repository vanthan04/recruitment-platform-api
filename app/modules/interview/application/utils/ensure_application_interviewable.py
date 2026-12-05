from __future__ import annotations

from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewApplicationNotInterviewableException,
)

# Raw strings (not the application module's ApplicationStatus enum) on purpose:
# IInterviewApplicationLookupPort types status as a plain string to avoid a
# cross-module domain-type import, so this guard stays on that boundary.
TERMINAL_APPLICATION_STATUSES = ("HIRED", "REJECTED", "WITHDRAWN")


def is_application_interviewable(status: str) -> bool:
    """Whether an application in this status can still have an interview
    scheduled — and so still be reminded about one."""
    return status not in TERMINAL_APPLICATION_STATUSES


def ensure_application_interviewable(status: str) -> None:
    if not is_application_interviewable(status):
        raise InterviewApplicationNotInterviewableException()
