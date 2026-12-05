from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.common.utils.time import to_iso_z, utcnow

JOB_APPLIED_EVENT = "job.applied"


@dataclass(frozen=True, kw_only=True)
class JobAppliedEvent:
    application_id: str
    user_id: str
    job_id: str
    cv_id: str
    recruiter_id: str
    job_title: str
    event_type: str = JOB_APPLIED_EVENT
    occurred_at: datetime = field(default_factory=utcnow)

    def to_payload(self) -> dict[str, Any]:
        return {
            "eventType": self.event_type,
            "applicationId": self.application_id,
            "userId": self.user_id,
            "jobId": self.job_id,
            "cvId": self.cv_id,
            "recruiterId": self.recruiter_id,
            "jobTitle": self.job_title,
            "occurredAt": to_iso_z(self.occurred_at),
        }
