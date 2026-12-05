"""Shared builders for the interview unit tests."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, create_autospec

from app.common.utils.time import utcnow
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
    InterviewApplicationLookupResult,
)
from app.modules.interview.application.ports.job_lookup_port import (
    IInterviewJobLookupPort,
    InterviewJobLookupResult,
)
from app.modules.interview.application.ports.mail_port import IInterviewMailPort
from app.modules.interview.application.ports.user_lookup_port import (
    IInterviewUserLookupPort,
    InterviewUserLookupResult,
)
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
    InterviewListItem,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)

INTERVIEW_ID = "11111111-1111-4111-8111-111111111111"


def in_hours(hours: float) -> Any:
    return utcnow() + timedelta(hours=hours)


def make_interview(**overrides: Any) -> InterviewSchedule:
    fields: dict[str, Any] = {
        "id": "interview-1",
        "job_application_id": "app-1",
        "scheduled_at": in_hours(24),
        "location": "Office",
        "created_by_id": "recruiter-1",
    }
    fields.update(overrides)
    return InterviewSchedule(**fields)


def make_session(**overrides: Any) -> InterviewSession:
    fields: dict[str, Any] = {"id": "session-1", "interview_id": "interview-1"}
    fields.update(overrides)
    return InterviewSession(**fields)


def make_item(
    *,
    interview_id: str = "interview-1",
    use_room: bool = False,
    application_status: str = "INTERVIEW",
    candidate_name: str | None = None,
    open_session_id: str | None = None,
    **interview_overrides: Any,
) -> InterviewListItem:
    interview_fields: dict[str, Any] = {
        "id": interview_id,
        "scheduled_at": in_hours(1),
        "use_room": use_room,
        "location": None if use_room else "Office",
    }
    interview_fields.update(interview_overrides)
    return InterviewListItem(
        interview=make_interview(**interview_fields),
        job_id="job-1",
        job_title="Backend Developer",
        candidate_id="candidate-1",
        candidate_name=candidate_name,
        recruiter_id="recruiter-1",
        application_status=application_status,
        open_session_id=open_session_id,
    )


def application(status: str = "INTERVIEW", **overrides: Any) -> InterviewApplicationLookupResult:
    fields: dict[str, Any] = {
        "id": "app-1",
        "user_id": "candidate-1",
        "job_id": "job-1",
        "status": status,
    }
    fields.update(overrides)
    return InterviewApplicationLookupResult(**fields)


def job(**overrides: Any) -> InterviewJobLookupResult:
    fields: dict[str, Any] = {
        "id": "job-1",
        "title": "Backend Developer",
        "posted_by_id": "recruiter-1",
    }
    fields.update(overrides)
    return InterviewJobLookupResult(**fields)


def user(user_id: str = "candidate-1", **overrides: Any) -> InterviewUserLookupResult:
    fields: dict[str, Any] = {
        "id": user_id,
        "email": "candidate@example.com",
        "full_name": "Candidate",
    }
    fields.update(overrides)
    return InterviewUserLookupResult(**fields)


class Ports:
    """Autospec'd repositories and ports (the Nest specs' ``jest.Mocked<...>``)."""

    def __init__(self) -> None:
        self.interviews = create_autospec(IInterviewScheduleRepository, instance=True)
        self.interviews.find_by_application_id.return_value = []
        self.interviews.save.side_effect = _echo
        self.interviews.update.side_effect = _echo
        self.applications = create_autospec(IInterviewApplicationLookupPort, instance=True)
        self.jobs = create_autospec(IInterviewJobLookupPort, instance=True)
        self.users = create_autospec(IInterviewUserLookupPort, instance=True)
        self.mail: AsyncMock = create_autospec(IInterviewMailPort, instance=True)
        self.reads = create_autospec(IInterviewReadRepository, instance=True)
        self.sessions = create_autospec(IInterviewSessionRepository, instance=True)
        self.sessions.find_open_by_interview_id.return_value = None
        self.sessions.save.side_effect = _echo
        self.sessions.update.side_effect = _echo


async def _echo(value: Any) -> Any:
    return value
