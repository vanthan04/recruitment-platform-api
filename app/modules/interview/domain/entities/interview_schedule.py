from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.common.domain.base_entity import BaseEntity
from app.common.domain.unset import UNSET
from app.common.utils.time import utcnow
from app.modules.interview.domain.exceptions.interview_exceptions import (
    CannotRescheduleCancelledInterviewException,
    InterviewAlreadyCancelledException,
    InterviewLocationOrMeetingLinkRequiredException,
    InterviewNotActionableException,
    InterviewTimeInPastException,
)
from app.modules.interview.domain.value_objects.interview_status import (
    ACTIONABLE_STATUSES,
    InterviewStatus,
)

INTERVIEW_REMINDER_LEAD = timedelta(hours=24)
"""A reminder goes out this long before the interview starts."""

INTERVIEW_SHORT_NOTICE_REMINDER_LEAD = timedelta(hours=2)
"""An interview set up (or last rescheduled) with less than a day's notice has no
24h point to remind at, so it is reminded this long before it starts instead —
unless it was set up with no more notice than this, in which case everyone was
told moments ago and a reminder would only be a duplicate."""


@dataclass(kw_only=True)
class InterviewSchedule(BaseEntity):
    job_application_id: str
    scheduled_at: datetime
    duration_minutes: int | None = None
    location: str | None = None
    meeting_link: str | None = None
    use_room: bool = False
    """The interview is held in the platform's own video room."""
    note: str | None = None
    status: InterviewStatus = InterviewStatus.SCHEDULED
    created_by_id: str | None = None
    """None once the recruiter who scheduled it has been deleted — attribution
    only, never used for ownership checks."""
    reminder_sent_at: datetime | None = None
    """When the reminder for the current ``scheduled_at`` was sent; None = not
    yet. Reset on reschedule."""

    def __post_init__(self) -> None:
        self._ensure_location_or_meeting_link()

    def reschedule(
        self,
        scheduled_at: datetime,
        location: Any = UNSET,
        meeting_link: Any = UNSET,
        note: Any = UNSET,
        duration_minutes: Any = UNSET,
        use_room: Any = UNSET,
    ) -> None:
        """Arguments left ``UNSET`` (``undefined``) keep their current value."""
        if self.status == InterviewStatus.CANCELLED:
            raise CannotRescheduleCancelledInterviewException()
        if self.status not in ACTIONABLE_STATUSES:
            raise InterviewNotActionableException("rescheduled")
        if scheduled_at <= utcnow():
            raise InterviewTimeInPastException()

        self.scheduled_at = scheduled_at
        if location is not UNSET:
            self.location = location
        if meeting_link is not UNSET:
            self.meeting_link = meeting_link
        if note is not UNSET:
            self.note = note
        if duration_minutes is not UNSET:
            self.duration_minutes = duration_minutes
        if use_room is not UNSET:
            self.use_room = use_room
        self._ensure_location_or_meeting_link()
        self.status = InterviewStatus.RESCHEDULED
        # The reminder that went out (if any) was for the old time — the new
        # one gets its own.
        self.reminder_sent_at = None

    def cancel(self) -> None:
        if self.status == InterviewStatus.CANCELLED:
            raise InterviewAlreadyCancelledException()
        if self.status not in ACTIONABLE_STATUSES:
            raise InterviewNotActionableException("cancelled")
        self.status = InterviewStatus.CANCELLED

    def complete(self) -> None:
        """Marks the interview as having taken place. Only valid from a still-pending state."""
        if self.status not in ACTIONABLE_STATUSES:
            raise InterviewNotActionableException("completed")
        self.status = InterviewStatus.COMPLETED

    def mark_no_show(self) -> None:
        """Marks the candidate as a no-show. Only valid from a still-pending state."""
        if self.status not in ACTIONABLE_STATUSES:
            raise InterviewNotActionableException("marked as no-show")
        self.status = InterviewStatus.NO_SHOW

    def is_reminder_due(self, now: datetime | None = None) -> bool:
        """Whether the reminder should be sent now. True at most once per
        scheduled time (``reminder_sent_at`` is the guard) and only while the
        interview is still pending and in the future.

        When it fires depends on how much notice the interview was given — the
        time it was last set up or rescheduled is ``updated_at``, since only
        those changes touch an active interview:

        - more than 24h of notice → 24h before the start;
        - between 2h and 24h → 2h before the start (there is no 24h mark left);
        - 2h or less → never; the booking email just went out.
        """
        now = now or utcnow()
        if not self.is_active() or self.reminder_sent_at:
            return False

        until_start = self.scheduled_at - now
        if until_start <= timedelta(0):
            return False

        notice = self.scheduled_at - self.updated_at
        if notice <= INTERVIEW_SHORT_NOTICE_REMINDER_LEAD:
            return False

        lead = (
            INTERVIEW_REMINDER_LEAD
            if notice > INTERVIEW_REMINDER_LEAD
            else INTERVIEW_SHORT_NOTICE_REMINDER_LEAD
        )
        return until_start <= lead

    def is_active(self) -> bool:
        """SCHEDULED or RESCHEDULED — still pending, as opposed to a terminal outcome."""
        return self.status in ACTIONABLE_STATUSES

    def _ensure_location_or_meeting_link(self) -> None:
        if not self.location and not self.meeting_link and not self.use_room:
            raise InterviewLocationOrMeetingLinkRequiredException()
