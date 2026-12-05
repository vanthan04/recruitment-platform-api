from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewSessionAlreadyEndedException,
)


@dataclass(kw_only=True)
class InterviewSession(BaseEntity):
    """One run of an interview. Open while ``ended_at`` is None; at most one open
    session per interview (enforced by the DB's partial unique index, and checked
    up front by StartInterviewSessionHandler for a clean error)."""

    interview_id: str
    started_at: datetime = field(default_factory=utcnow)
    ended_at: datetime | None = None
    started_by_id: str | None = None
    """None once the user who started it has been deleted — attribution only."""

    def is_open(self) -> bool:
        return self.ended_at is None

    def end(self, at: datetime | None = None) -> None:
        if not self.is_open():
            raise InterviewSessionAlreadyEndedException()
        self.ended_at = at or utcnow()
