from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow

APPLICATION_STATUS_CHANGED_EVENT = "application.status_changed"


@dataclass(frozen=True, kw_only=True)
class ApplicationStatusChangedEvent:
    application_id: str
    candidate_id: str
    job_id: str
    job_title: str
    status: str
    event_type: str = APPLICATION_STATUS_CHANGED_EVENT
    occurred_at: datetime = field(default_factory=utcnow)
