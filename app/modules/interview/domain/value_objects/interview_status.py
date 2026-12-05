from __future__ import annotations

from enum import StrEnum


class InterviewStatus(StrEnum):
    SCHEDULED = "SCHEDULED"
    RESCHEDULED = "RESCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


ACTIONABLE_STATUSES = (InterviewStatus.SCHEDULED, InterviewStatus.RESCHEDULED)
"""The "still pending" statuses, as opposed to a terminal outcome."""
