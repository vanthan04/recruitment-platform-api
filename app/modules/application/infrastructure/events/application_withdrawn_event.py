from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow

APPLICATION_WITHDRAWN_EVENT = "application.withdrawn"


@dataclass(frozen=True, kw_only=True)
class ApplicationWithdrawnEvent:
    """Emitted after a candidate withdraws their own application.

    Separate from ApplicationStatusChangedEvent on purpose: that one means "a
    recruiter moved the application" and drives a notification *to the
    candidate*. Reusing it here would notify the candidate about their own
    action and tell the recruiter nothing."""

    application_id: str
    candidate_id: str
    job_id: str
    event_type: str = APPLICATION_WITHDRAWN_EVENT
    occurred_at: datetime = field(default_factory=utcnow)
