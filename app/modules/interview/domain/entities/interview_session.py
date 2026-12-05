from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewSessionAlreadyEndedException,
    InterviewSessionNotOpenException,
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
    monitoring_consent_at: datetime | None = None
    """When the candidate opted in to AI monitoring in this session; None = not monitored."""
    monitoring_notice_version: str | None = None
    """Version of the monitoring notice the candidate was shown when consenting."""

    def is_open(self) -> bool:
        return self.ended_at is None

    def record_monitoring_consent(self, notice_version: str, at: datetime | None = None) -> None:
        """Records the candidate's opt-in to AI monitoring. Only while the session
        is open. Re-starting under the same notice (e.g. after a reconnect) keeps
        the original consent; agreeing to a different notice version is a new
        consent and replaces it, so the record always names the terms currently
        in force."""
        if not self.is_open():
            raise InterviewSessionNotOpenException()
        if self.monitoring_consent_at and self.monitoring_notice_version == notice_version:
            return
        self.monitoring_consent_at = at or utcnow()
        self.monitoring_notice_version = notice_version

    def end(self, at: datetime | None = None) -> None:
        if not self.is_open():
            raise InterviewSessionAlreadyEndedException()
        self.ended_at = at or utcnow()
