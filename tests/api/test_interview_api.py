"""HTTP contract of /interviews."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.common.utils.time import utcnow
from app.modules.interview.domain.repositories.interview_read_repository import (
    PaginatedInterviewItems,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from tests.unit.interview.helpers import (
    INTERVIEW_ID,
    Ports,
    application,
    job,
    make_interview,
    make_item,
    make_session,
    user,
)

from .conftest import GRANTS, bearer

MEET = "https://meet.google.com/abc-defg-hij"
BASE = "/api/v1/interviews"
APPLICATION_ID = "22222222-2222-4222-8222-222222222222"
CREATED = datetime(2026, 1, 1)


@pytest.fixture(autouse=True)
def interview_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.RECRUITER] = frozenset(
        p.value
        for p in (
            Permission.INTERVIEW_CREATE,
            Permission.INTERVIEW_UPDATE,
            Permission.INTERVIEW_READ,
        )
    )
    GRANTS[UserRole.CANDIDATE] = frozenset({Permission.INTERVIEW_READ.value})
    yield
    GRANTS.clear()
    GRANTS.update(saved)


class Api(Ports):
    def __init__(self) -> None:
        super().__init__()

        async def save(interview: Any) -> Any:
            interview.id = INTERVIEW_ID
            interview.created_at = interview.updated_at = CREATED
            return interview

        self.interviews.save.side_effect = save


@pytest.fixture
def api(client: TestClient) -> Api:
    from app.modules.interview.application.ports.application_lookup_port import (
        IInterviewApplicationLookupPort,
    )
    from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
    from app.modules.interview.application.ports.mail_port import IInterviewMailPort
    from app.modules.interview.application.ports.user_lookup_port import (
        IInterviewUserLookupPort,
    )
    from app.modules.interview.domain.repositories.interview_read_repository import (
        IInterviewReadRepository,
    )
    from app.modules.interview.domain.repositories.interview_schedule_repository import (
        IInterviewScheduleRepository,
    )
    from app.modules.interview.domain.repositories.interview_session_repository import (
        IInterviewSessionRepository,
    )

    a = Api()
    container = client.app.state.container  # type: ignore[attr-defined]
    for key, mock in (
        (IInterviewScheduleRepository, a.interviews),
        (IInterviewApplicationLookupPort, a.applications),
        (IInterviewJobLookupPort, a.jobs),
        (IInterviewUserLookupPort, a.users),
        (IInterviewMailPort, a.mail),
        (IInterviewReadRepository, a.reads),
        (IInterviewSessionRepository, a.sessions),
    ):
        container.override(key, mock)
    return a


def recruiter() -> dict[str, str]:
    return bearer("recruiter-1", UserRole.RECRUITER)


def candidate() -> dict[str, str]:
    return bearer("candidate-1", UserRole.CANDIDATE)


def in_a_day() -> str:
    return (utcnow() + timedelta(days=1)).isoformat(timespec="milliseconds") + "Z"


# ─── POST /interviews ───────────────────────────────────────


def test_schedule(client: TestClient, api: Api) -> None:
    api.applications.find_by_id.return_value = application("SHORTLISTED", id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job()
    api.users.find_by_id.return_value = user()

    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day(), "meetingLink": MEET},
        headers=recruiter(),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Interview scheduled successfully"
    assert list(body["data"]) == [
        "id",
        "jobApplicationId",
        "scheduledAt",
        "durationMinutes",
        "location",
        "meetingLink",
        "note",
        "status",
        "createdById",
        "createdAt",
        "updatedAt",
    ]
    assert body["data"]["status"] == "SCHEDULED"
    assert body["data"]["meetingLink"] == MEET
    assert body["data"]["createdAt"] == "2026-01-01T00:00:00.000Z"
    api.mail.send_email.assert_awaited_once()


def test_schedule_validation_messages_in_nest_order(client: TestClient, api: Api) -> None:
    response = client.post(
        BASE,
        json={"scheduledAt": "tomorrow", "location": 5, "durationMinutes": 0},
        headers=recruiter(),
    )

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == ", ".join(
        [
            # class-validator runs a property's decorators bottom-up.
            "jobApplicationId should not be empty",
            "jobApplicationId must be a UUID",
            "scheduledAt must be a valid ISO 8601 date string",
            "location must be shorter than or equal to 500 characters",
            "location must be a string",
            "durationMinutes must not be less than 1",
        ]
    )


def test_schedule_rejects_unknown_properties(client: TestClient, api: Api) -> None:
    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day(), "hack": 1},
        headers=recruiter(),
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "link",
    [
        "https://zoom.us/j/123",
        "http://meet.google.com/abc-defg-hij",
        "https://meet.google.com.evil.example/abc",
        "https://meet.google.com/",
    ],
)
def test_schedule_rejects_a_link_that_is_not_google_meet(
    client: TestClient, api: Api, link: str
) -> None:
    api.applications.find_by_id.return_value = application("SHORTLISTED", id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job()

    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day(), "meetingLink": link},
        headers=recruiter(),
    )

    assert response.status_code == 400
    assert response.json()["code"] == "INTERVIEW_MEETING_LINK_NOT_GOOGLE_MEET"
    api.interviews.save.assert_not_awaited()


def test_schedule_no_longer_accepts_use_room(client: TestClient, api: Api) -> None:
    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day(), "useRoom": True},
        headers=recruiter(),
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_schedule_without_any_where(client: TestClient, api: Api) -> None:
    api.applications.find_by_id.return_value = application("SHORTLISTED", id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job()

    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day()},
        headers=recruiter(),
    )

    assert response.status_code == 400
    assert response.json()["code"] == "INTERVIEW_LOCATION_OR_LINK_REQUIRED"


def test_schedule_for_someone_elses_job(client: TestClient, api: Api) -> None:
    api.applications.find_by_id.return_value = application("SHORTLISTED", id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job(posted_by_id="recruiter-2")

    response = client.post(
        BASE,
        json={"jobApplicationId": APPLICATION_ID, "scheduledAt": in_a_day(), "location": "HQ"},
        headers=recruiter(),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "INTERVIEW_SCHEDULE_ACCESS_DENIED"


def test_candidate_cannot_schedule(client: TestClient, api: Api) -> None:
    response = client.post(BASE, json={}, headers=candidate())
    assert response.status_code == 403


# ─── GET /interviews ────────────────────────────────────────


def test_list(client: TestClient, api: Api) -> None:
    api.reads.find_for_participant.return_value = PaginatedInterviewItems(
        items=[make_item(interview_id=INTERVIEW_ID, open_session_id="session-1")], total=3
    )

    response = client.get(
        f"{BASE}?page=2&limit=1&status=SCHEDULED&upcoming=true&inProgress=true",
        headers=candidate(),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Interviews retrieved successfully"
    assert body["metadata"] == {"total": 3, "page": 2, "limit": 1}
    [item] = body["data"]
    assert item["viewerRole"] == "CANDIDATE"
    assert item["inProgress"] is True
    assert item["jobTitle"] == "Backend Developer"
    passed = api.reads.find_for_participant.call_args.args[0]
    assert passed.status == InterviewStatus.SCHEDULED
    assert passed.upcoming is True
    assert passed.in_progress is True


def test_list_validates_the_query(client: TestClient, api: Api) -> None:
    response = client.get(f"{BASE}?status=DONE&upcoming=yes", headers=candidate())
    assert response.status_code == 400
    message = response.json()["message"]
    assert message.startswith("status must be one of the following values: SCHEDULED")
    assert message.endswith("upcoming must be a boolean value")


def test_list_requires_authentication(client: TestClient, api: Api) -> None:
    assert client.get(BASE).status_code == 401


# ─── GET /interviews/application/:id and /interviews/:id ───


def test_list_by_application(client: TestClient, api: Api) -> None:
    api.applications.find_by_id.return_value = application(id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job()
    api.interviews.find_by_application_id.return_value = [
        make_interview(id=INTERVIEW_ID, created_at=CREATED, updated_at=CREATED)
    ]

    response = client.get(f"{BASE}/application/{APPLICATION_ID}", headers=candidate())

    assert response.status_code == 200
    assert [i["id"] for i in response.json()["data"]] == [INTERVIEW_ID]


def test_list_by_application_for_a_stranger(client: TestClient, api: Api) -> None:
    api.applications.find_by_id.return_value = application(id=APPLICATION_ID)
    api.jobs.find_by_id.return_value = job()

    response = client.get(
        f"{BASE}/application/{APPLICATION_ID}", headers=bearer("candidate-9", UserRole.CANDIDATE)
    )

    assert response.status_code == 403
    assert response.json()["code"] == "INTERVIEW_VIEW_NOT_ALLOWED"


def test_get_one(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID)

    response = client.get(f"{BASE}/{INTERVIEW_ID}", headers=recruiter())

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Interview retrieved successfully"
    assert body["data"]["viewerRole"] == "RECRUITER"
    assert body["data"]["inProgress"] is False


def test_get_one_missing(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = None
    response = client.get(f"{BASE}/{INTERVIEW_ID}", headers=recruiter())
    assert response.status_code == 404
    assert response.json()["code"] == "INTERVIEW_NOT_FOUND"


# ─── Recruiter status changes ───────────────────────────────


@pytest.fixture
def owned(api: Api) -> None:
    api.interviews.find_by_id.return_value = make_interview(
        id=INTERVIEW_ID, created_at=CREATED, updated_at=CREATED
    )
    api.applications.find_by_id.return_value = application()
    api.jobs.find_by_id.return_value = job()
    api.users.find_by_id.return_value = user()


@pytest.mark.usefixtures("owned")
@pytest.mark.parametrize(
    ("path", "status", "message"),
    [
        ("cancel", "CANCELLED", "Interview cancelled successfully"),
        ("complete", "COMPLETED", "Interview marked as completed"),
        ("no-show", "NO_SHOW", "Interview marked as no-show"),
    ],
)
def test_status_changes(client: TestClient, api: Api, path: str, status: str, message: str) -> None:
    response = client.patch(f"{BASE}/{INTERVIEW_ID}/{path}", headers=recruiter())

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == message
    assert body["data"]["status"] == status


@pytest.mark.usefixtures("owned")
def test_reschedule(client: TestClient, api: Api) -> None:
    response = client.patch(
        f"{BASE}/{INTERVIEW_ID}", json={"note": "Bring a laptop"}, headers=recruiter()
    )

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Interview rescheduled successfully"
    assert body["data"]["status"] == "RESCHEDULED"
    assert body["data"]["note"] == "Bring a laptop"
    assert body["data"]["location"] == "Office"


@pytest.mark.usefixtures("owned")
def test_reschedule_rejects_a_link_that_is_not_google_meet(client: TestClient, api: Api) -> None:
    response = client.patch(
        f"{BASE}/{INTERVIEW_ID}", json={"meetingLink": "https://zoom.us/j/1"}, headers=recruiter()
    )

    assert response.status_code == 400
    assert response.json()["code"] == "INTERVIEW_MEETING_LINK_NOT_GOOGLE_MEET"
    api.interviews.update.assert_not_awaited()


@pytest.mark.usefixtures("owned")
def test_cancel_twice(client: TestClient, api: Api) -> None:
    api.interviews.find_by_id.return_value = make_interview(
        id=INTERVIEW_ID, status=InterviewStatus.CANCELLED
    )
    response = client.patch(f"{BASE}/{INTERVIEW_ID}/cancel", headers=recruiter())
    assert response.status_code == 400
    assert response.json()["code"] == "INTERVIEW_ALREADY_CANCELLED"


def test_candidate_cannot_cancel(client: TestClient, api: Api) -> None:
    response = client.patch(f"{BASE}/{INTERVIEW_ID}/cancel", headers=candidate())
    assert response.status_code == 403


# ─── Sessions ───────────────────────────────────────────────


def test_start_session(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID)

    response = client.post(f"{BASE}/{INTERVIEW_ID}/sessions", headers=candidate())

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Interview session started"
    assert list(body["data"]) == [
        "id",
        "interviewId",
        "startedAt",
        "endedAt",
        "startedById",
        "status",
    ]
    assert body["data"]["status"] == "IN_PROGRESS"
    assert body["data"]["startedById"] == "candidate-1"


def test_start_session_twice(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID)
    api.sessions.find_open_by_interview_id.return_value = make_session(interview_id=INTERVIEW_ID)

    response = client.post(f"{BASE}/{INTERVIEW_ID}/sessions", headers=candidate())

    assert response.status_code == 400
    assert response.json()["code"] == "INTERVIEW_SESSION_ALREADY_OPEN"


def test_list_sessions(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID)
    api.sessions.find_by_interview_id.return_value = [
        make_session(interview_id=INTERVIEW_ID, ended_at=utcnow())
    ]

    response = client.get(f"{BASE}/{INTERVIEW_ID}/sessions", headers=recruiter())

    assert response.status_code == 200
    assert response.json()["message"] == "Interview sessions retrieved successfully"
    assert [s["status"] for s in response.json()["data"]] == ["ENDED"]


def test_end_session(client: TestClient, api: Api) -> None:
    api.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID)
    api.sessions.find_by_id.return_value = make_session(interview_id=INTERVIEW_ID)

    response = client.patch(f"{BASE}/{INTERVIEW_ID}/sessions/session-1/end", headers=recruiter())

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Interview session ended"
    assert body["data"]["status"] == "ENDED"


def test_the_in_platform_room_is_gone(client: TestClient, api: Api) -> None:
    # Online interviews are a Google Meet link; there is no room to join.
    response = client.post(f"{BASE}/{INTERVIEW_ID}/room/join", headers=candidate())
    assert response.status_code == 404
