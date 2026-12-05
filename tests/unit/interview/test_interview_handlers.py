"""Port of the interview command/query handler specs: cancel, complete, mark-no-show,
reschedule, schedule, start/end session, record-monitoring-consent,
get-room-join-info and interview-queries."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import create_autospec

import pytest

from app.common.exceptions.domain_exception import UnauthorizedDomainException
from app.common.utils.time import utcnow
from app.modules.interview.application.commands.cancel_interview_command import (
    CancelInterviewCommand,
    CancelInterviewHandler,
)
from app.modules.interview.application.commands.complete_interview_command import (
    CompleteInterviewCommand,
    CompleteInterviewHandler,
)
from app.modules.interview.application.commands.end_interview_session_command import (
    EndInterviewSessionCommand,
    EndInterviewSessionHandler,
)
from app.modules.interview.application.commands.mark_interview_no_show_command import (
    MarkInterviewNoShowCommand,
    MarkInterviewNoShowHandler,
)
from app.modules.interview.application.commands.record_monitoring_consent_command import (
    RecordMonitoringConsentCommand,
    RecordMonitoringConsentHandler,
)
from app.modules.interview.application.commands.reschedule_interview_command import (
    RescheduleInterviewCommand,
    RescheduleInterviewHandler,
    RescheduleInterviewInput,
)
from app.modules.interview.application.commands.schedule_interview_command import (
    ScheduleInterviewCommand,
    ScheduleInterviewHandler,
    ScheduleInterviewInput,
)
from app.modules.interview.application.commands.start_interview_session_command import (
    StartInterviewSessionCommand,
    StartInterviewSessionHandler,
)
from app.modules.interview.application.ports.interview_room_provider_port import (
    IInterviewRoomProvider,
    RoomJoinInfo,
    RoomParticipantContext,
)
from app.modules.interview.application.queries.get_interview_query import (
    GetInterviewHandler,
    GetInterviewQuery,
)
from app.modules.interview.application.queries.get_room_join_info_query import (
    GetRoomJoinInfoHandler,
    GetRoomJoinInfoQuery,
)
from app.modules.interview.application.queries.list_interview_sessions_query import (
    ListInterviewSessionsHandler,
    ListInterviewSessionsQuery,
)
from app.modules.interview.application.queries.list_interviews_by_application_query import (
    ListInterviewsByApplicationHandler,
    ListInterviewsByApplicationQuery,
)
from app.modules.interview.application.queries.list_my_interviews_query import (
    ListMyInterviewsHandler,
    ListMyInterviewsQuery,
)
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewAccessNotAllowedException,
    InterviewAlreadyScheduledException,
    InterviewApplicationNotFoundException,
    InterviewApplicationNotInterviewableException,
    InterviewMonitoringNotAllowedException,
    InterviewNotActionableException,
    InterviewNotFoundException,
    InterviewRoomNotEnabledException,
    InterviewSessionAlreadyEndedException,
    InterviewSessionAlreadyOpenException,
    InterviewSessionNotFoundException,
    InterviewSessionNotOpenException,
    InterviewTimeInPastException,
    InterviewViewNotAllowedException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    ListInterviewsFilter,
    PaginatedInterviewItems,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from tests.unit.interview.helpers import (
    Ports,
    application,
    in_hours,
    job,
    make_interview,
    make_item,
    make_session,
    user,
)


def iso_in_hours(hours: float) -> str:
    return (utcnow() + timedelta(hours=hours)).isoformat(timespec="milliseconds") + "Z"


@pytest.fixture
def ports() -> Ports:
    return Ports()


# ─── Recruiter-side commands (cancel / complete / no-show / reschedule) ─────


def _cancel(p: Ports) -> Any:
    handler = CancelInterviewHandler(p.interviews, p.applications, p.jobs, p.users, p.mail)
    return handler.execute(CancelInterviewCommand("recruiter-1", "interview-1"))


def _complete(p: Ports) -> Any:
    handler = CompleteInterviewHandler(p.interviews, p.applications, p.jobs)
    return handler.execute(CompleteInterviewCommand("recruiter-1", "interview-1"))


def _no_show(p: Ports) -> Any:
    handler = MarkInterviewNoShowHandler(p.interviews, p.applications, p.jobs)
    return handler.execute(MarkInterviewNoShowCommand("recruiter-1", "interview-1"))


def _reschedule(p: Ports) -> Any:
    handler = RescheduleInterviewHandler(p.interviews, p.applications, p.jobs, p.users, p.mail)
    return handler.execute(
        RescheduleInterviewCommand(
            "recruiter-1",
            "interview-1",
            RescheduleInterviewInput(scheduled_at=iso_in_hours(48)),
        )
    )


RECRUITER_COMMANDS = [
    pytest.param(_cancel, "WITHDRAWN", id="cancel"),
    pytest.param(_complete, "REJECTED", id="complete"),
    pytest.param(_no_show, "HIRED", id="no-show"),
    pytest.param(_reschedule, "HIRED", id="reschedule"),
]


class TestRecruiterCommands:
    @pytest.mark.parametrize(("run", "terminal_status"), RECRUITER_COMMANDS)
    async def test_rejects_when_the_application_is_already_terminal(
        self, ports: Ports, run: Any, terminal_status: str
    ) -> None:
        ports.interviews.find_by_id.return_value = make_interview()
        ports.applications.find_by_id.return_value = application(terminal_status)

        with pytest.raises(InterviewApplicationNotInterviewableException):
            await run(ports)
        ports.jobs.find_by_id.assert_not_called()

    @pytest.mark.parametrize(("run", "terminal_status"), RECRUITER_COMMANDS)
    async def test_allows_it_when_the_application_is_still_in_progress(
        self, ports: Ports, run: Any, terminal_status: str
    ) -> None:
        ports.interviews.find_by_id.return_value = make_interview()
        ports.applications.find_by_id.return_value = application("INTERVIEW")
        ports.jobs.find_by_id.return_value = job()
        ports.users.find_by_id.return_value = user()

        await run(ports)

        ports.interviews.update.assert_awaited()

    @pytest.mark.parametrize(("run", "terminal_status"), RECRUITER_COMMANDS)
    async def test_rejects_a_recruiter_who_did_not_post_the_job(
        self, ports: Ports, run: Any, terminal_status: str
    ) -> None:
        ports.interviews.find_by_id.return_value = make_interview()
        ports.applications.find_by_id.return_value = application()
        ports.jobs.find_by_id.return_value = job(posted_by_id="recruiter-2")

        with pytest.raises(UnauthorizedDomainException):
            await run(ports)
        ports.interviews.update.assert_not_called()

    @pytest.mark.parametrize(("run", "terminal_status"), RECRUITER_COMMANDS)
    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, run: Any, terminal_status: str
    ) -> None:
        ports.interviews.find_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await run(ports)

    async def test_cancel_emails_the_candidate(self, ports: Ports) -> None:
        ports.interviews.find_by_id.return_value = make_interview()
        ports.applications.find_by_id.return_value = application()
        ports.jobs.find_by_id.return_value = job()
        ports.users.find_by_id.return_value = user()

        result = await _cancel(ports)

        assert result.status == InterviewStatus.CANCELLED
        options = ports.mail.send_email.call_args.args[0]
        assert options.to == "candidate@example.com"
        assert "đã bị huỷ" in options.subject

    async def test_reschedule_keeps_the_time_when_none_is_given(self, ports: Ports) -> None:
        interview = make_interview()
        original = interview.scheduled_at
        ports.interviews.find_by_id.return_value = interview
        ports.applications.find_by_id.return_value = application()
        ports.jobs.find_by_id.return_value = job()
        ports.users.find_by_id.return_value = None

        handler = RescheduleInterviewHandler(
            ports.interviews, ports.applications, ports.jobs, ports.users, ports.mail
        )
        result = await handler.execute(
            RescheduleInterviewCommand(
                "recruiter-1", "interview-1", RescheduleInterviewInput(note="bring laptop")
            )
        )

        assert result.scheduled_at == original
        assert result.note == "bring laptop"
        assert result.status == InterviewStatus.RESCHEDULED
        ports.mail.send_email.assert_not_called()


# ─── ScheduleInterviewHandler ───────────────────────────────


class TestScheduleInterview:
    @pytest.fixture
    def handler(self, ports: Ports) -> ScheduleInterviewHandler:
        return ScheduleInterviewHandler(
            ports.interviews, ports.applications, ports.jobs, ports.users, ports.mail
        )

    @staticmethod
    def command(**overrides: Any) -> ScheduleInterviewCommand:
        fields: dict[str, Any] = {
            "job_application_id": "app-1",
            "scheduled_at": iso_in_hours(24),
            "location": "Office",
        }
        fields.update(overrides)
        return ScheduleInterviewCommand("recruiter-1", ScheduleInterviewInput(**fields))

    @pytest.fixture
    def shortlisted(self, ports: Ports) -> None:
        ports.applications.find_by_id.return_value = application("SHORTLISTED")
        ports.jobs.find_by_id.return_value = job()
        ports.users.find_by_id.return_value = user()

    async def test_rejects_an_already_terminal_application(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.applications.find_by_id.return_value = application("REJECTED")
        with pytest.raises(InterviewApplicationNotInterviewableException):
            await handler.execute(self.command())
        ports.jobs.find_by_id.assert_not_called()

    @pytest.mark.usefixtures("shortlisted")
    async def test_allows_scheduling_for_a_non_terminal_application(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        result = await handler.execute(self.command())

        ports.interviews.save.assert_awaited()
        saved = ports.interviews.save.call_args.args[0]
        assert saved.created_by_id == "recruiter-1"
        assert saved.use_room is False
        assert result.status == InterviewStatus.SCHEDULED
        options = ports.mail.send_email.call_args.args[0]
        assert options.subject == 'Bạn có lịch phỏng vấn cho vị trí "Backend Developer"'

    @pytest.mark.usefixtures("shortlisted")
    async def test_rejects_a_second_active_interview_for_the_same_application(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.interviews.find_by_application_id.return_value = [
            make_interview(scheduled_at=in_hours(1), status=InterviewStatus.SCHEDULED)
        ]
        with pytest.raises(InterviewAlreadyScheduledException):
            await handler.execute(self.command())
        ports.interviews.save.assert_not_called()

    @pytest.mark.usefixtures("shortlisted")
    async def test_allows_scheduling_when_the_only_prior_interview_was_cancelled(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.interviews.find_by_application_id.return_value = [
            make_interview(scheduled_at=in_hours(1), status=InterviewStatus.CANCELLED)
        ]
        await handler.execute(self.command())
        ports.interviews.save.assert_awaited()

    @pytest.mark.usefixtures("shortlisted")
    async def test_still_returns_the_created_interview_when_the_email_fails(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.mail.send_email.side_effect = RuntimeError("SMTP timeout")
        result = await handler.execute(self.command())
        assert result is not None
        ports.interviews.save.assert_awaited()

    @pytest.mark.usefixtures("shortlisted")
    async def test_rejects_a_time_in_the_past(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        with pytest.raises(InterviewTimeInPastException):
            await handler.execute(self.command(scheduled_at=iso_in_hours(-1)))
        ports.interviews.save.assert_not_called()

    @pytest.mark.usefixtures("shortlisted")
    async def test_rejects_a_recruiter_who_did_not_post_the_job(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.jobs.find_by_id.return_value = job(posted_by_id="recruiter-2")
        with pytest.raises(UnauthorizedDomainException) as raised:
            await handler.execute(self.command())
        assert raised.value.code == "INTERVIEW_SCHEDULE_ACCESS_DENIED"

    async def test_throws_not_found_for_an_unknown_application(
        self, ports: Ports, handler: ScheduleInterviewHandler
    ) -> None:
        ports.applications.find_by_id.return_value = None
        with pytest.raises(InterviewApplicationNotFoundException):
            await handler.execute(self.command())


# ─── Sessions ───────────────────────────────────────────────


class TestStartInterviewSession:
    @pytest.fixture
    def handler(self, ports: Ports) -> StartInterviewSessionHandler:
        return StartInterviewSessionHandler(ports.reads, ports.sessions)

    @staticmethod
    def item(**overrides: Any) -> Any:
        return make_item(candidate_name="Cand Idate", **overrides)

    @pytest.mark.parametrize("user_id", ["candidate-1", "recruiter-1"])
    async def test_lets_a_participant_start_a_session(
        self, ports: Ports, handler: StartInterviewSessionHandler, user_id: str
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item()

        result = await handler.execute(StartInterviewSessionCommand(user_id, "interview-1"))

        assert result.status == "IN_PROGRESS"
        assert result.interview_id == "interview-1"
        assert result.started_by_id == user_id
        assert ports.sessions.save.await_count == 1

    async def test_rejects_a_user_who_is_neither_candidate_nor_recruiter(
        self, ports: Ports, handler: StartInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item()
        with pytest.raises(InterviewAccessNotAllowedException):
            await handler.execute(StartInterviewSessionCommand("other-recruiter", "interview-1"))
        ports.sessions.save.assert_not_called()

    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, handler: StartInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await handler.execute(StartInterviewSessionCommand("candidate-1", "nope"))

    @pytest.mark.parametrize(
        "status",
        [InterviewStatus.COMPLETED, InterviewStatus.CANCELLED, InterviewStatus.NO_SHOW],
    )
    async def test_rejects_starting_a_finished_interview(
        self, ports: Ports, handler: StartInterviewSessionHandler, status: InterviewStatus
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item(status=status)
        with pytest.raises(InterviewNotActionableException) as raised:
            await handler.execute(StartInterviewSessionCommand("candidate-1", "interview-1"))
        assert raised.value.message == "Only scheduled interviews can be started"
        ports.sessions.save.assert_not_called()

    async def test_allows_starting_a_rescheduled_interview(
        self, ports: Ports, handler: StartInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item(status=InterviewStatus.RESCHEDULED)
        result = await handler.execute(StartInterviewSessionCommand("candidate-1", "interview-1"))
        assert result.status == "IN_PROGRESS"

    @pytest.mark.parametrize("application_status", ["HIRED", "REJECTED", "WITHDRAWN"])
    async def test_rejects_starting_when_the_application_is_terminal(
        self, ports: Ports, handler: StartInterviewSessionHandler, application_status: str
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item(application_status=application_status)
        with pytest.raises(InterviewApplicationNotInterviewableException):
            await handler.execute(StartInterviewSessionCommand("candidate-1", "interview-1"))

    async def test_rejects_a_second_start_while_a_session_is_open(
        self, ports: Ports, handler: StartInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item()
        ports.sessions.find_open_by_interview_id.return_value = make_session()
        with pytest.raises(InterviewSessionAlreadyOpenException):
            await handler.execute(StartInterviewSessionCommand("candidate-1", "interview-1"))
        ports.sessions.save.assert_not_called()

    async def test_propagates_the_already_open_error_from_a_concurrent_start(
        self, ports: Ports, handler: StartInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = self.item()
        ports.sessions.save.side_effect = InterviewSessionAlreadyOpenException()
        with pytest.raises(InterviewSessionAlreadyOpenException):
            await handler.execute(StartInterviewSessionCommand("candidate-1", "interview-1"))


class TestEndInterviewSession:
    @pytest.fixture
    def handler(self, ports: Ports) -> EndInterviewSessionHandler:
        ports.reads.find_item_by_id.return_value = make_item()
        return EndInterviewSessionHandler(ports.reads, ports.sessions)

    @staticmethod
    def command(user_id: str = "candidate-1", session_id: str = "session-1") -> Any:
        return EndInterviewSessionCommand(user_id, "interview-1", session_id)

    @pytest.mark.parametrize("user_id", ["candidate-1", "recruiter-1"])
    async def test_lets_a_participant_end_an_open_session(
        self, ports: Ports, handler: EndInterviewSessionHandler, user_id: str
    ) -> None:
        ports.sessions.find_by_id.return_value = make_session()

        result = await handler.execute(self.command(user_id))

        assert result.status == "ENDED"
        assert isinstance(result.ended_at, datetime)
        assert ports.sessions.update.await_count == 1

    async def test_can_still_end_a_stale_session_after_the_interview_has_finished(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = make_item(status=InterviewStatus.COMPLETED)
        ports.sessions.find_by_id.return_value = make_session()
        result = await handler.execute(self.command("recruiter-1"))
        assert result.status == "ENDED"

    async def test_rejects_a_non_participant_before_looking_at_the_session(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        with pytest.raises(InterviewAccessNotAllowedException):
            await handler.execute(self.command("stranger"))
        ports.sessions.find_by_id.assert_not_called()

    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await handler.execute(EndInterviewSessionCommand("candidate-1", "nope", "session-1"))

    async def test_treats_a_session_of_another_interview_as_not_found(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        ports.sessions.find_by_id.return_value = make_session(interview_id="other-interview")
        with pytest.raises(InterviewSessionNotFoundException):
            await handler.execute(self.command())
        ports.sessions.update.assert_not_called()

    async def test_throws_not_found_for_an_unknown_session(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        ports.sessions.find_by_id.return_value = None
        with pytest.raises(InterviewSessionNotFoundException):
            await handler.execute(self.command(session_id="nope"))

    async def test_rejects_ending_a_session_that_already_ended(
        self, ports: Ports, handler: EndInterviewSessionHandler
    ) -> None:
        ports.sessions.find_by_id.return_value = make_session(ended_at=utcnow())
        with pytest.raises(InterviewSessionAlreadyEndedException):
            await handler.execute(self.command())
        ports.sessions.update.assert_not_called()


class TestRecordMonitoringConsent:
    @pytest.fixture
    def session(self, ports: Ports) -> Any:
        session = make_session()
        ports.reads.find_item_by_id.return_value = make_item(use_room=True)
        ports.sessions.find_open_by_interview_id.return_value = session
        return session

    @pytest.fixture
    def handler(self, ports: Ports, session: Any) -> RecordMonitoringConsentHandler:
        return RecordMonitoringConsentHandler(ports.reads, ports.sessions)

    @staticmethod
    async def run(
        handler: RecordMonitoringConsentHandler, user_id: str = "candidate-1", version: str = "v1"
    ) -> Any:
        return await handler.execute(
            RecordMonitoringConsentCommand(user_id, "interview-1", version)
        )

    async def test_records_the_candidate_consent_on_the_open_session(
        self, ports: Ports, handler: RecordMonitoringConsentHandler
    ) -> None:
        result = await self.run(handler)

        assert result.session_id == "session-1"
        assert result.notice_version == "v1"
        assert isinstance(result.consented_at, datetime)
        assert ports.sessions.update.call_args.args[0].monitoring_notice_version == "v1"

    async def test_keeps_the_original_consent_under_the_same_notice(
        self, ports: Ports, handler: RecordMonitoringConsentHandler, session: Any
    ) -> None:
        first = datetime(2026, 11, 9, 10, 0)
        session.record_monitoring_consent("v1", first)

        result = await self.run(handler, "candidate-1", "v1")

        assert result.consented_at == first
        assert result.notice_version == "v1"
        ports.sessions.update.assert_not_called()

    async def test_records_a_new_consent_for_a_different_notice_version(
        self, ports: Ports, handler: RecordMonitoringConsentHandler, session: Any
    ) -> None:
        first = utcnow() - timedelta(minutes=1)
        session.record_monitoring_consent("v1", first)

        result = await self.run(handler, "candidate-1", "v2")

        assert result.notice_version == "v2"
        assert result.consented_at > first
        assert ports.sessions.update.await_count == 1

    async def test_refuses_the_recruiter(
        self, ports: Ports, handler: RecordMonitoringConsentHandler
    ) -> None:
        with pytest.raises(InterviewMonitoringNotAllowedException):
            await self.run(handler, "recruiter-1")
        ports.sessions.update.assert_not_called()

    async def test_refuses_a_non_participant(self, handler: RecordMonitoringConsentHandler) -> None:
        with pytest.raises(InterviewAccessNotAllowedException):
            await self.run(handler, "stranger")

    async def test_refuses_an_interview_not_held_in_the_platform_room(
        self, ports: Ports, handler: RecordMonitoringConsentHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = make_item(use_room=False)
        with pytest.raises(InterviewRoomNotEnabledException):
            await self.run(handler)

    async def test_refuses_when_no_session_is_open(
        self, ports: Ports, handler: RecordMonitoringConsentHandler
    ) -> None:
        ports.sessions.find_open_by_interview_id.return_value = None
        with pytest.raises(InterviewSessionNotOpenException):
            await self.run(handler)

    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, handler: RecordMonitoringConsentHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await self.run(handler)


# ─── Queries ────────────────────────────────────────────────


class TestGetRoomJoinInfo:
    @pytest.fixture
    def provider(self) -> Any:
        provider = create_autospec(IInterviewRoomProvider, instance=True)
        provider.issue_join_info.return_value = RoomJoinInfo(provider="p2p", ice_servers=[])
        return provider

    @pytest.fixture
    def handler(self, ports: Ports, provider: Any) -> GetRoomJoinInfoHandler:
        ports.reads.find_item_by_id.return_value = make_item(use_room=True)
        ports.sessions.find_open_by_interview_id.return_value = make_session()
        return GetRoomJoinInfoHandler(ports.reads, ports.sessions, provider)

    @pytest.mark.parametrize(
        ("user_id", "role"), [("candidate-1", "CANDIDATE"), ("recruiter-1", "RECRUITER")]
    )
    async def test_issues_join_info_to_a_participant(
        self, handler: GetRoomJoinInfoHandler, provider: Any, user_id: str, role: str
    ) -> None:
        result = await handler.execute(GetRoomJoinInfoQuery(user_id, "interview-1"))

        assert result.to_dict() == {
            "sessionId": "session-1",
            "join": {"provider": "p2p", "iceServers": []},
        }
        provider.issue_join_info.assert_awaited_with(
            RoomParticipantContext(interview_id="interview-1", user_id=user_id, role=role)
        )

    async def test_rejects_a_non_participant_without_issuing_anything(
        self, handler: GetRoomJoinInfoHandler, provider: Any
    ) -> None:
        with pytest.raises(InterviewAccessNotAllowedException):
            await handler.execute(GetRoomJoinInfoQuery("stranger", "interview-1"))
        provider.issue_join_info.assert_not_called()

    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, handler: GetRoomJoinInfoHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await handler.execute(GetRoomJoinInfoQuery("candidate-1", "nope"))

    async def test_rejects_an_interview_that_does_not_use_the_room(
        self, ports: Ports, handler: GetRoomJoinInfoHandler, provider: Any
    ) -> None:
        ports.reads.find_item_by_id.return_value = make_item(use_room=False)
        with pytest.raises(InterviewRoomNotEnabledException):
            await handler.execute(GetRoomJoinInfoQuery("candidate-1", "interview-1"))
        provider.issue_join_info.assert_not_called()

    async def test_rejects_while_no_session_is_open(
        self, ports: Ports, handler: GetRoomJoinInfoHandler, provider: Any
    ) -> None:
        ports.sessions.find_open_by_interview_id.return_value = None
        with pytest.raises(InterviewSessionNotOpenException):
            await handler.execute(GetRoomJoinInfoQuery("candidate-1", "interview-1"))
        provider.issue_join_info.assert_not_called()


class TestGetInterview:
    @pytest.fixture
    def handler(self, ports: Ports) -> GetInterviewHandler:
        ports.reads.find_item_by_id.return_value = make_item(candidate_name="Cand Idate")
        return GetInterviewHandler(ports.reads)

    async def test_returns_the_interview_with_the_requester_role_candidate(
        self, handler: GetInterviewHandler
    ) -> None:
        result = await handler.execute(GetInterviewQuery("candidate-1", "interview-1"))
        assert result.id == "interview-1"
        assert result.job_title == "Backend Developer"
        assert result.candidate_name == "Cand Idate"
        assert result.viewer_role == "CANDIDATE"

    async def test_returns_the_role_recruiter_for_the_job_owner(
        self, handler: GetInterviewHandler
    ) -> None:
        result = await handler.execute(GetInterviewQuery("recruiter-1", "interview-1"))
        assert result.viewer_role == "RECRUITER"

    async def test_rejects_a_different_recruiter_or_candidate(
        self, handler: GetInterviewHandler
    ) -> None:
        with pytest.raises(InterviewAccessNotAllowedException):
            await handler.execute(GetInterviewQuery("recruiter-2", "interview-1"))

    async def test_throws_not_found_for_an_unknown_interview(
        self, ports: Ports, handler: GetInterviewHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = None
        with pytest.raises(InterviewNotFoundException):
            await handler.execute(GetInterviewQuery("candidate-1", "nope"))

    async def test_reports_an_interview_with_an_open_session_as_in_progress(
        self, ports: Ports, handler: GetInterviewHandler
    ) -> None:
        ports.reads.find_item_by_id.return_value = make_item(open_session_id="session-1")
        result = await handler.execute(GetInterviewQuery("recruiter-1", "interview-1"))
        assert result.in_progress is True

    async def test_reports_an_interview_without_an_open_session_as_not_in_progress(
        self, handler: GetInterviewHandler
    ) -> None:
        result = await handler.execute(GetInterviewQuery("recruiter-1", "interview-1"))
        assert result.in_progress is False


class TestListMyInterviews:
    async def test_passes_the_in_progress_filter_to_the_repository(self, ports: Ports) -> None:
        ports.reads.find_for_participant.return_value = PaginatedInterviewItems(items=[], total=0)
        await ListMyInterviewsHandler(ports.reads).execute(
            ListMyInterviewsQuery("recruiter-1", 1, 10, None, None, True)
        )
        assert ports.reads.find_for_participant.call_args.args[0].in_progress is True

    async def test_passes_filters_through_and_maps_role_and_pagination(self, ports: Ports) -> None:
        ports.reads.find_for_participant.return_value = PaginatedInterviewItems(
            items=[make_item(interview_id="i-1"), make_item(interview_id="i-2")], total=7
        )

        result = await ListMyInterviewsHandler(ports.reads).execute(
            ListMyInterviewsQuery("candidate-1", 2, 2, InterviewStatus.SCHEDULED, True)
        )

        ports.reads.find_for_participant.assert_awaited_with(
            ListInterviewsFilter(
                user_id="candidate-1",
                status=InterviewStatus.SCHEDULED,
                upcoming=True,
                page=2,
                limit=2,
            )
        )
        assert result.total == 7
        assert result.page == 2
        assert [i.viewer_role for i in result.interviews] == ["CANDIDATE", "CANDIDATE"]


class TestListInterviewSessions:
    @pytest.fixture
    def handler(self, ports: Ports) -> ListInterviewSessionsHandler:
        ports.reads.find_item_by_id.return_value = make_item()
        return ListInterviewSessionsHandler(ports.reads, ports.sessions)

    async def test_returns_sessions_for_a_participant(
        self, ports: Ports, handler: ListInterviewSessionsHandler
    ) -> None:
        ports.sessions.find_by_interview_id.return_value = [
            make_session(),
            make_session(id="session-2", ended_at=utcnow()),
        ]
        result = await handler.execute(ListInterviewSessionsQuery("recruiter-1", "interview-1"))
        assert [s.status for s in result] == ["IN_PROGRESS", "ENDED"]

    async def test_rejects_a_non_participant_without_touching_the_sessions(
        self, ports: Ports, handler: ListInterviewSessionsHandler
    ) -> None:
        with pytest.raises(InterviewAccessNotAllowedException):
            await handler.execute(ListInterviewSessionsQuery("stranger", "interview-1"))
        ports.sessions.find_by_interview_id.assert_not_called()


class TestListInterviewsByApplication:
    @pytest.fixture
    def handler(self, ports: Ports) -> ListInterviewsByApplicationHandler:
        ports.applications.find_by_id.return_value = application()
        ports.jobs.find_by_id.return_value = job()
        ports.interviews.find_by_application_id.return_value = [make_interview()]
        return ListInterviewsByApplicationHandler(ports.interviews, ports.applications, ports.jobs)

    @pytest.mark.parametrize("user_id", ["candidate-1", "recruiter-1"])
    async def test_lists_for_the_candidate_and_the_job_owner(
        self, handler: ListInterviewsByApplicationHandler, user_id: str
    ) -> None:
        result = await handler.execute(ListInterviewsByApplicationQuery(user_id, "app-1"))
        assert [i.id for i in result] == ["interview-1"]

    async def test_rejects_anyone_else(self, handler: ListInterviewsByApplicationHandler) -> None:
        with pytest.raises(InterviewViewNotAllowedException):
            await handler.execute(ListInterviewsByApplicationQuery("stranger", "app-1"))
