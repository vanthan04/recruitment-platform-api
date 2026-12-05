"""Port of interview-schedule.entity.spec.ts, interview-schedule-room.spec.ts and
interview-session.entity.spec.ts."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest

from app.common.exceptions.domain_exception import BusinessRuleViolationException
from app.common.utils.time import utcnow
from app.modules.interview.domain.entities.interview_schedule import (
    InterviewSchedule,
    is_google_meet_link,
)
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewLocationOrMeetingLinkRequiredException,
    InterviewMeetingLinkNotGoogleMeetException,
    InterviewSessionAlreadyEndedException,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from tests.unit.interview.helpers import in_hours

HOUR = timedelta(hours=1)


def make_interview(**overrides: Any) -> InterviewSchedule:
    fields: dict[str, Any] = {
        "job_application_id": "application-1",
        "scheduled_at": in_hours(24),
        "location": None,
        "meeting_link": "https://meet.google.com/abc-defg-hij",
        "note": None,
        "created_by_id": "recruiter-1",
    }
    fields.update(overrides)
    return InterviewSchedule.create(**fields)


class TestCreate:
    def test_defaults_to_scheduled(self) -> None:
        assert make_interview().status == InterviewStatus.SCHEDULED

    def test_throws_when_both_location_and_meeting_link_are_missing(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_interview(location=None, meeting_link=None)

    def test_accepts_a_location_only_interview(self) -> None:
        interview = make_interview(location="123 Main St", meeting_link=None)
        assert interview.location == "123 Main St"


class TestReschedule:
    def test_updates_scheduled_at_and_sets_rescheduled(self) -> None:
        interview = make_interview()
        new_date = in_hours(48)
        interview.reschedule(new_date)
        assert interview.scheduled_at is new_date
        assert interview.status == InterviewStatus.RESCHEDULED

    def test_throws_when_the_new_time_is_not_in_the_future(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_interview().reschedule(utcnow() - timedelta(seconds=1))

    @pytest.mark.parametrize("finish", ["cancel", "complete", "mark_no_show"])
    def test_throws_for_a_finished_interview(self, finish: str) -> None:
        interview = make_interview()
        getattr(interview, finish)()
        with pytest.raises(BusinessRuleViolationException):
            interview.reschedule(in_hours(1))

    def test_cancelled_has_its_own_code(self) -> None:
        interview = make_interview()
        interview.cancel()
        with pytest.raises(BusinessRuleViolationException) as raised:
            interview.reschedule(in_hours(1))
        assert raised.value.code == "INTERVIEW_CANNOT_RESCHEDULE_CANCELLED"

    def test_unset_arguments_keep_their_value_and_none_clears(self) -> None:
        interview = make_interview(location="Office", note="bring CV")
        interview.reschedule(in_hours(2), note=None)
        assert interview.location == "Office"
        assert interview.note is None


class TestCancel:
    def test_sets_cancelled(self) -> None:
        interview = make_interview()
        interview.cancel()
        assert interview.status == InterviewStatus.CANCELLED

    def test_throws_when_already_cancelled(self) -> None:
        interview = make_interview()
        interview.cancel()
        with pytest.raises(BusinessRuleViolationException) as raised:
            interview.cancel()
        assert raised.value.code == "INTERVIEW_ALREADY_CANCELLED"

    @pytest.mark.parametrize("finish", ["complete", "mark_no_show"])
    def test_throws_for_a_finished_interview(self, finish: str) -> None:
        interview = make_interview()
        getattr(interview, finish)()
        with pytest.raises(BusinessRuleViolationException) as raised:
            interview.cancel()
        assert raised.value.message == "Only scheduled interviews can be cancelled"


class TestComplete:
    @pytest.mark.parametrize("status", [InterviewStatus.SCHEDULED, InterviewStatus.RESCHEDULED])
    def test_sets_completed(self, status: InterviewStatus) -> None:
        interview = make_interview(status=status)
        interview.complete()
        assert interview.status == InterviewStatus.COMPLETED

    @pytest.mark.parametrize("finish", ["cancel", "complete"])
    def test_throws_for_a_finished_interview(self, finish: str) -> None:
        interview = make_interview()
        getattr(interview, finish)()
        with pytest.raises(BusinessRuleViolationException):
            interview.complete()


class TestMarkNoShow:
    def test_sets_no_show(self) -> None:
        interview = make_interview()
        interview.mark_no_show()
        assert interview.status == InterviewStatus.NO_SHOW

    def test_throws_for_a_cancelled_interview(self) -> None:
        interview = make_interview()
        interview.cancel()
        with pytest.raises(BusinessRuleViolationException) as raised:
            interview.mark_no_show()
        assert raised.value.message == "Only scheduled interviews can be marked as no-show"


class TestDurationMinutes:
    def test_defaults_to_none(self) -> None:
        assert make_interview().duration_minutes is None

    def test_is_settable_via_the_constructor(self) -> None:
        assert make_interview(duration_minutes=45).duration_minutes == 45

    def test_is_updatable_via_reschedule(self) -> None:
        interview = make_interview(duration_minutes=30)
        interview.reschedule(in_hours(1), duration_minutes=60)
        assert interview.duration_minutes == 60


class TestGoogleMeetLink:
    @pytest.mark.parametrize(
        "link",
        [
            "https://meet.google.com/abc-defg-hij",
            "https://meet.google.com/abc-defg-hij?authuser=0",
            "https://MEET.google.com/lookup/xyz",
        ],
    )
    def test_accepts_google_meet_links(self, link: str) -> None:
        assert is_google_meet_link(link) is True
        assert make_interview(meeting_link=link).meeting_link == link

    @pytest.mark.parametrize(
        "link",
        [
            "https://zoom.us/j/123",
            "http://meet.google.com/abc-defg-hij",
            "https://meet.google.com",
            "https://meet.google.com/",
            "https://meet.google.com.evil.example/abc",
            "https://evil.example/meet.google.com/abc",
            "https://user@meet.google.com/abc",
            "https://meet.google.com:8443/abc",
            "javascript:alert(1)",
            "meet.google.com/abc-defg-hij",
        ],
    )
    def test_create_rejects_anything_else(self, link: str) -> None:
        assert is_google_meet_link(link) is False
        with pytest.raises(InterviewMeetingLinkNotGoogleMeetException):
            make_interview(meeting_link=link)

    def test_the_rejection_is_a_business_rule_violation(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_interview(meeting_link="https://zoom.us/j/1")

    def test_reschedule_rejects_a_new_link_that_is_not_google_meet(self) -> None:
        interview = make_interview()
        with pytest.raises(InterviewMeetingLinkNotGoogleMeetException):
            interview.reschedule(in_hours(1), meeting_link="https://zoom.us/j/1")
        assert interview.meeting_link == "https://meet.google.com/abc-defg-hij"
        assert interview.status == InterviewStatus.SCHEDULED

    def test_reschedule_accepts_a_new_google_meet_link(self) -> None:
        interview = make_interview(location="Office", meeting_link=None)
        interview.reschedule(in_hours(1), meeting_link="https://meet.google.com/new-link-abc")
        assert interview.meeting_link == "https://meet.google.com/new-link-abc"

    def test_a_stored_legacy_link_loads_and_survives_a_reschedule_that_keeps_it(self) -> None:
        # Rows saved before the Google Meet rule are loaded as they are.
        interview = InterviewSchedule(
            job_application_id="application-1",
            scheduled_at=in_hours(24),
            meeting_link="https://zoom.us/j/legacy",
            created_by_id="recruiter-1",
        )
        interview.reschedule(in_hours(2), note="moved")
        assert interview.meeting_link == "https://zoom.us/j/legacy"
        assert interview.status == InterviewStatus.RESCHEDULED

    def test_a_stored_row_without_any_where_still_loads(self) -> None:
        # Interviews held in the former in-platform room have neither.
        interview = InterviewSchedule(
            job_application_id="application-1",
            scheduled_at=in_hours(24),
            created_by_id="recruiter-1",
        )
        assert interview.location is None and interview.meeting_link is None

    def test_reschedule_cannot_remove_the_last_where(self) -> None:
        interview = make_interview(location=None)
        with pytest.raises(InterviewLocationOrMeetingLinkRequiredException):
            interview.reschedule(in_hours(1), meeting_link=None)


# ─── Reminders ───────────────────────────────────────────────

START = datetime(2026, 6, 10, 9, 0)


def hours_before_start(hours: float) -> datetime:
    return START - hours * HOUR


def with_notice(notice_hours: float, **overrides: Any) -> InterviewSchedule:
    """An interview that starts at START and was set up ``notice_hours`` earlier."""
    return make_interview(
        scheduled_at=START, updated_at=hours_before_start(notice_hours), **overrides
    )


class TestReminders:
    def test_starts_with_no_reminder_sent(self) -> None:
        assert make_interview().reminder_sent_at is None

    # plenty of notice (more than 24h)
    def test_not_due_earlier_than_24h_before(self) -> None:
        assert with_notice(72).is_reminder_due(hours_before_start(25)) is False

    @pytest.mark.parametrize("hours", [24, 10, 0.1])
    def test_due_from_24h_before_up_to_the_start(self, hours: float) -> None:
        assert with_notice(72).is_reminder_due(hours_before_start(hours)) is True

    @pytest.mark.parametrize("hours", [0, -1])
    def test_never_due_once_started(self, hours: float) -> None:
        assert with_notice(72).is_reminder_due(hours_before_start(hours)) is False

    # short notice (between 2h and 24h)
    @pytest.mark.parametrize("hours", [9, 3])
    def test_short_notice_waits_until_2h_before(self, hours: float) -> None:
        assert with_notice(10).is_reminder_due(hours_before_start(hours)) is False

    @pytest.mark.parametrize("hours", [2, 1])
    def test_short_notice_is_due_from_2h_before(self, hours: float) -> None:
        assert with_notice(10).is_reminder_due(hours_before_start(hours)) is True

    def test_exactly_24h_of_notice_is_short_notice(self) -> None:
        assert with_notice(24).is_reminder_due(hours_before_start(10)) is False
        assert with_notice(24).is_reminder_due(hours_before_start(2)) is True

    # booked moments ago (2h of notice or less)
    def test_never_reminds_with_2h_of_notice_or_less(self) -> None:
        interview = with_notice(2)
        assert interview.is_reminder_due(hours_before_start(2)) is False
        assert interview.is_reminder_due(hours_before_start(1)) is False
        assert with_notice(0.5).is_reminder_due(hours_before_start(0.25)) is False

    def test_does_remind_with_just_over_2h_of_notice(self) -> None:
        assert with_notice(2.5).is_reminder_due(hours_before_start(2)) is True

    # other guards
    def test_not_due_once_sent(self) -> None:
        interview = with_notice(72, reminder_sent_at=hours_before_start(24))
        assert interview.is_reminder_due(hours_before_start(10)) is False

    @pytest.mark.parametrize(
        "status",
        [InterviewStatus.CANCELLED, InterviewStatus.COMPLETED, InterviewStatus.NO_SHOW],
    )
    def test_not_due_for_a_finished_interview(self, status: InterviewStatus) -> None:
        assert with_notice(72, status=status).is_reminder_due(hours_before_start(10)) is False

    def test_due_for_a_rescheduled_interview(self) -> None:
        interview = with_notice(72, status=InterviewStatus.RESCHEDULED)
        assert interview.is_reminder_due(hours_before_start(10)) is True

    def test_reschedule_clears_the_sent_marker(self) -> None:
        interview = make_interview(reminder_sent_at=utcnow(), scheduled_at=in_hours(48))
        interview.reschedule(in_hours(72))
        assert interview.reminder_sent_at is None

    def test_a_refused_reschedule_leaves_the_marker(self) -> None:
        sent_at = utcnow()
        interview = make_interview(status=InterviewStatus.CANCELLED, reminder_sent_at=sent_at)
        with pytest.raises(BusinessRuleViolationException):
            interview.reschedule(in_hours(72))
        assert interview.reminder_sent_at is sent_at


class TestInterviewSession:
    def test_starts_open_with_started_at_defaulting_to_now(self) -> None:
        before = utcnow()
        session = InterviewSession(interview_id="i-1")
        assert session.is_open() is True
        assert session.ended_at is None
        assert session.started_by_id is None
        assert session.started_at >= before

    def test_end_closes_at_the_given_time(self) -> None:
        session = InterviewSession(interview_id="i-1")
        at = datetime(2026, 11, 9, 10, 0)
        session.end(at)
        assert session.is_open() is False
        assert session.ended_at == at

    def test_end_on_an_ended_session_throws_and_keeps_the_original_time(self) -> None:
        first = datetime(2026, 11, 9, 10, 0)
        session = InterviewSession(interview_id="i-1", ended_at=first)
        with pytest.raises(InterviewSessionAlreadyEndedException):
            session.end(utcnow())
        assert session.ended_at == first
