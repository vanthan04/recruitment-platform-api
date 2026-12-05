from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.common.utils.time import to_iso_z, utcnow

CV_UPLOADED_EVENT = "cv.uploaded"


@dataclass(frozen=True, kw_only=True)
class CvUploadedEvent:
    """Emitted after a CV is durably saved (storage + DB row). The ai module
    analyzes it asynchronously; this module never waits on that."""

    cv_id: str
    user_id: str
    event_type: str = CV_UPLOADED_EVENT
    occurred_at: datetime = field(default_factory=utcnow)

    def to_payload(self) -> dict[str, Any]:
        return {
            "eventType": self.event_type,
            "cvId": self.cv_id,
            "userId": self.user_id,
            "occurredAt": to_iso_z(self.occurred_at),
        }
