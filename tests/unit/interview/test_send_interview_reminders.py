"""Port of send-interview-reminders.command.spec.ts and send-interview-reminders.cron.spec.ts."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import create_autospec

import pytest

from app.common.cqrs.bus import CommandBus
from app.modules.interview.application.commands.send_interview_reminders_command import (
    SendInterviewRemindersCommand,
    SendInterviewRemindersHandler,
    SendInterviewRemindersResult,
)
from app.modules.interview.application.jobs.send_interview_reminders_cron import (
    SendInterviewRemindersCron,
)
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from tests.unit.interview.helpers import Ports, application, job, user

HOUR = timedelta(hours=1)
NOW = datetime(2026, 6, 10, 9, 0)


def in_hours(hours: float) -> datetime:
    return NOW + hours * HOUR


def make_interview(
    *, starts_in_hours: float = 20, booked_hours_ago: float = 72, **rest: Any
) -> InterviewSchedule:
    """An interview starting ``starts_in_hours`` from NOW, set up well in advance
    unless ``booked_hours_ago`` says otherwise."""
    fields: dict[str, Any] = {
        "id": "interview-1",
        "job_application_id": "app-1",
        "scheduled_at": in_hours(starts_in_hours),
        "updated_at": NOW - booked_hours_ago * HOUR,
        "location": None,
        "meeting_link": "https://meet.google.com/abc-defg-hij",
        "note": None,
        "created_by_id": "recruiter-1",
    }
    fields.update(rest)
    return InterviewSchedule(**fields)


async def _find_user(id: str) -> Any:
    if id == "candidate-1":
        return user(id, email="candidate@example.com", full_name="Nguyễn Văn A")
    return user(id, email="recruiter@example.com", full_name="Recruiter One")


@pytest.fixture
def ports() -> Ports:
    p = Ports()
    p.interviews.find_unreminded_starting_between.return_value = []
    p.interviews.claim_reminder.return_value = True
    p.applications.find_by_id.return_value = application()
    p.jobs.find_by_id.return_value = job(title="Backend Engineer")
    p.users.find_by_id.side_effect = _find_user
    p.mail.send_email.return_value = None
    return p


@pytest.fixture
def handler(ports: Ports) -> SendInterviewRemindersHandler:
    return SendInterviewRemindersHandler(
        ports.interviews, ports.applications, ports.jobs, ports.users, ports.mail
    )


def sent(ports: Ports) -> list[Any]:
    return [call.args[0] for call in ports.mail.send_email.call_args_list]


async def run(handler: SendInterviewRemindersHandler) -> SendInterviewRemindersResult:
    return await handler.execute(SendInterviewRemindersCommand(NOW))


def result(considered: int, reminded: int) -> SendInterviewRemindersResult:
    return SendInterviewRemindersResult(considered=considered, reminded=reminded)


async def test_scans_the_next_24_hours(
    handler: SendInterviewRemindersHandler, ports: Ports
) -> None:
    await run(handler)
    args = ports.interviews.find_unreminded_starting_between.call_args.args
    assert args[0] == NOW
    assert args[1] == in_hours(24)
    assert isinstance(args[2], int)


async def test_does_nothing_when_no_interview_is_coming_up(
    handler: SendInterviewRemindersHandler, ports: Ports
) -> None:
    assert await run(handler) == result(0, 0)
    ports.mail.send_email.assert_not_called()


class TestADueInterview:
    @pytest.fixture(autouse=True)
    def _due(self, ports: Ports) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [make_interview()]

    async def test_emails_both_the_candidate_and_the_recruiter(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        assert await run(handler) == result(1, 1)
        assert sorted(m.to for m in sent(ports)) == [
            "candidate@example.com",
            "recruiter@example.com",
        ]

    async def test_tailors_each_email(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        await run(handler)
        by_recipient = {m.to: m for m in sent(ports)}
        assert "Nguyễn Văn A" in by_recipient["recruiter@example.com"].html
        assert "Nguyễn Văn A" not in by_recipient["candidate@example.com"].html
        assert (
            by_recipient["candidate@example.com"].subject
            == 'Nhắc lịch phỏng vấn cho vị trí "Backend Engineer"'
        )

    async def test_claims_the_reminder_for_exactly_this_interview_and_time_before_sending(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        order: list[str] = []

        async def claim(*_: Any) -> bool:
            order.append("claim")
            return True

        async def send(*_: Any) -> None:
            order.append("send")

        ports.interviews.claim_reminder.side_effect = claim
        ports.mail.send_email.side_effect = send

        await run(handler)

        ports.interviews.claim_reminder.assert_called_with("interview-1", in_hours(20), NOW)
        assert order[0] == "claim"

    async def test_sends_nothing_when_another_instance_already_claimed_it(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.claim_reminder.return_value = False
        assert await run(handler) == result(1, 0)
        ports.mail.send_email.assert_not_called()

    async def test_still_reminds_the_candidate_when_the_recruiters_email_fails(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        async def send(options: Any) -> None:
            if options.to == "recruiter@example.com":
                raise RuntimeError("smtp down")

        ports.mail.send_email.side_effect = send
        assert await run(handler) == result(1, 1)
        assert ports.mail.send_email.await_count == 2

    async def test_reminds_the_one_who_exists_if_the_other_user_has_been_deleted(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        async def find(id: str) -> Any:
            if id == "candidate-1":
                return user(id, email="candidate@example.com", full_name="Nguyễn Văn A")
            return None

        ports.users.find_by_id.side_effect = find
        await run(handler)
        assert [m.to for m in sent(ports)] == ["candidate@example.com"]

    async def test_does_not_claim_or_send_when_neither_person_can_be_found(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.users.find_by_id.side_effect = None
        ports.users.find_by_id.return_value = None
        assert await run(handler) == result(1, 0)
        ports.interviews.claim_reminder.assert_not_called()


class TestNotDueOrNotValid:
    async def test_skips_a_short_notice_interview_not_at_its_2h_mark_yet(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        # Booked an hour ago for 9h from now -> 10h of notice -> no 24h mark, so
        # the reminder waits until 2h before the start.
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(starts_in_hours=9, booked_hours_ago=1)
        ]
        assert await run(handler) == result(1, 0)
        ports.interviews.claim_reminder.assert_not_called()

    async def test_skips_one_booked_moments_ago(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(starts_in_hours=1, booked_hours_ago=0.5)
        ]
        assert await run(handler) == result(1, 0)
        ports.mail.send_email.assert_not_called()

    async def test_sends_the_2h_reminder_for_a_late_booking_once_it_is_2h_out(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(starts_in_hours=2, booked_hours_ago=3)
        ]
        assert await run(handler) == result(1, 1)

    @pytest.mark.parametrize("status", ["HIRED", "REJECTED", "WITHDRAWN"])
    async def test_skips_an_interview_whose_application_is_terminal_without_claiming(
        self, handler: SendInterviewRemindersHandler, ports: Ports, status: str
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [make_interview()]
        ports.applications.find_by_id.return_value = application(status)
        assert await run(handler) == result(1, 0)
        ports.interviews.claim_reminder.assert_not_called()
        ports.mail.send_email.assert_not_called()

    async def test_skips_an_interview_whose_application_or_job_no_longer_exists(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [make_interview()]
        ports.applications.find_by_id.return_value = None
        assert await run(handler) == result(1, 0)

        ports.applications.find_by_id.return_value = application()
        ports.jobs.find_by_id.return_value = None
        assert await run(handler) == result(1, 0)

        ports.interviews.claim_reminder.assert_not_called()

    async def test_skips_a_cancelled_interview_even_if_the_repository_returned_it(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(status=InterviewStatus.CANCELLED)
        ]
        assert await run(handler) == result(1, 0)


class TestABatch:
    async def test_keeps_going_after_one_interview_fails(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(id="broken", job_application_id="app-broken"),
            make_interview(id="fine", job_application_id="app-1"),
        ]

        async def find(id: str) -> Any:
            if id == "app-broken":
                raise RuntimeError("db hiccup")
            return application(id=id)

        ports.applications.find_by_id.side_effect = find

        assert await run(handler) == result(2, 1)
        assert ports.interviews.claim_reminder.await_count == 1
        assert ports.interviews.claim_reminder.call_args.args[0] == "fine"

    async def test_reminds_each_interview_in_the_batch(
        self, handler: SendInterviewRemindersHandler, ports: Ports
    ) -> None:
        ports.interviews.find_unreminded_starting_between.return_value = [
            make_interview(id="a"),
            make_interview(id="b"),
            make_interview(id="c"),
        ]
        assert await run(handler) == result(3, 3)
        assert ports.mail.send_email.await_count == 6


class TestSendInterviewRemindersCron:
    async def test_dispatches_a_send_interview_reminders_command(self) -> None:
        bus = create_autospec(CommandBus, instance=True)
        await SendInterviewRemindersCron(bus).handle()
        bus.execute.assert_awaited_once()
        assert isinstance(bus.execute.call_args.args[0], SendInterviewRemindersCommand)

    async def test_does_not_let_a_failing_run_escape(self) -> None:
        bus = create_autospec(CommandBus, instance=True)
        bus.execute.side_effect = RuntimeError("db down")
        await SendInterviewRemindersCron(bus).handle()
