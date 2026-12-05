"""Port of interview-room.gateway.spec.ts."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.common.security.jwt_service import JwtService
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)
from app.modules.interview.infrastructure.events.interview_room_closed_event import (
    InterviewRoomClosedEvent,
)
from app.modules.interview.infrastructure.gateways.interview_room_gateway import (
    SIGNAL_LIMIT,
    InterviewRoomGateway,
    room_name,
    user_room,
)
from app.modules.user.application.events.user_session_revoked_event import (
    UserSessionRevokedEvent,
)
from tests.factories import make_settings
from tests.unit.interview.helpers import INTERVIEW_ID, make_item, make_session

ROOM = room_name(INTERVIEW_ID)
OFFER = {"description": {"type": "offer", "sdp": "v=0"}}


class Harness:
    """An InterviewRoomGateway with python-socketio's server-facing calls replaced
    by in-memory fakes (the Nest spec's fake ``client``/``server``): sessions and
    room membership are tracked so join/leave/signal can be followed."""

    def __init__(self) -> None:
        self.reads = create_autospec(IInterviewReadRepository, instance=True)
        self.reads.find_item_by_id.return_value = make_item(
            interview_id=INTERVIEW_ID, use_room=True
        )
        self.session_repository = create_autospec(IInterviewSessionRepository, instance=True)
        self.session_repository.find_open_by_interview_id.return_value = make_session(
            interview_id=INTERVIEW_ID
        )
        self.gateway = InterviewRoomGateway(
            make_settings(), JwtService(), self.reads, self.session_repository
        )
        self.sessions: dict[str, dict[str, Any]] = {}
        self.members: dict[str, set[str]] = {}
        g = self.gateway
        g.emit = AsyncMock()  # type: ignore[method-assign]
        g.enter_room = AsyncMock(side_effect=self._enter)  # type: ignore[method-assign]
        g.leave_room = AsyncMock(side_effect=self._leave)  # type: ignore[method-assign]
        g.save_session = AsyncMock(side_effect=self._save)  # type: ignore[method-assign]
        g.get_session = AsyncMock(side_effect=lambda sid: dict(self.sessions.get(sid, {})))  # type: ignore[method-assign]
        g.disconnect_room = AsyncMock()  # type: ignore[method-assign]
        g.room_sids = lambda room: sorted(self.members.get(room, set()))  # type: ignore[method-assign]
        g.in_room = lambda sid, room: sid in self.members.get(room, set())  # type: ignore[method-assign]

    async def _enter(self, sid: str, room: str) -> None:
        self.members.setdefault(room, set()).add(sid)

    async def _leave(self, sid: str, room: str) -> None:
        self.members.get(room, set()).discard(sid)

    async def _save(self, sid: str, data: dict[str, Any]) -> None:
        self.sessions[sid] = dict(data)

    def connect(self, user_id: str, sid: str | None = None) -> str:
        sid = sid or f"sock-{user_id}"
        self.sessions[sid] = {"userId": user_id}
        return sid

    async def join(self, user_id: str, sid: str | None = None) -> str:
        sid = self.connect(user_id, sid)
        await self.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})
        self.gateway.emit.reset_mock()  # type: ignore[attr-defined]
        return sid

    def emitted(self, event: str) -> list[Any]:
        return [c for c in self.gateway.emit.await_args_list if c.args[0] == event]  # type: ignore[attr-defined]

    def to_sid(self, event: str, sid: str) -> list[Any]:
        return [c.args[1] for c in self.emitted(event) if c.kwargs.get("to") == sid]

    def to_room(self, event: str) -> list[Any]:
        return [c for c in self.emitted(event) if c.kwargs.get("room") == ROOM]

    def errors(self, sid: str) -> list[str]:
        return [p["message"] for p in self.to_sid("room:error", sid)]


@pytest.fixture
def h() -> Harness:
    return Harness()


class TestConnection:
    async def test_disconnects_a_handshake_without_an_access_token_cookie(self, h: Harness) -> None:
        accepted = await h.gateway.on_connect("sock-x", {})

        assert accepted is False
        assert h.errors("sock-x") == ["Unauthorized"]
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]

    async def test_a_revoked_session_disconnects_the_users_sockets(self, h: Harness) -> None:
        await h.gateway.handle_session_revoked(UserSessionRevokedEvent("candidate-1"))
        h.gateway.disconnect_room.assert_awaited_once_with(user_room("candidate-1"))  # type: ignore[attr-defined]


class TestRoomJoin:
    @pytest.mark.parametrize(
        ("user_id", "role"), [("candidate-1", "CANDIDATE"), ("recruiter-1", "RECRUITER")]
    )
    async def test_lets_a_participant_join_and_tells_the_room(
        self, h: Harness, user_id: str, role: str
    ) -> None:
        sid = h.connect(user_id)

        await h.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})

        assert sid in h.members[ROOM]
        assert h.to_sid("room:joined", sid) == [
            {"interviewId": INTERVIEW_ID, "sessionId": "session-1", "role": role, "peers": []}
        ]
        [peer_joined] = h.to_room("room:peer-joined")
        assert peer_joined.args[1] == {"userId": user_id, "role": role}
        assert peer_joined.kwargs["skip_sid"] == sid

    async def test_lists_the_peer_already_in_the_room(self, h: Harness) -> None:
        await h.join("recruiter-1")
        sid = h.connect("candidate-1")

        await h.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})

        [joined] = h.to_sid("room:joined", sid)
        assert joined["peers"] == [{"userId": "recruiter-1", "role": "RECRUITER"}]

    async def test_replaces_an_earlier_socket_of_the_same_user(self, h: Harness) -> None:
        older = await h.join("candidate-1", "older")
        newer = h.connect("candidate-1", "newer")

        await h.gateway.on_join(newer, {"interviewId": INTERVIEW_ID})

        assert h.to_sid("room:replaced", older) == [{"interviewId": INTERVIEW_ID}]
        assert h.members[ROOM] == {newer}

    async def test_refuses_a_user_who_is_not_a_participant(self, h: Harness) -> None:
        sid = h.connect("stranger")
        await h.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})
        assert h.errors(sid)
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]

    async def test_refuses_an_interview_that_does_not_use_the_room(self, h: Harness) -> None:
        h.reads.find_item_by_id.return_value = make_item(interview_id=INTERVIEW_ID, use_room=False)
        sid = h.connect("candidate-1")

        await h.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})

        assert "does not use" in h.errors(sid)[-1]
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]

    async def test_refuses_while_no_session_is_open(self, h: Harness) -> None:
        h.session_repository.find_open_by_interview_id.return_value = None
        sid = h.connect("candidate-1")

        await h.gateway.on_join(sid, {"interviewId": INTERVIEW_ID})

        assert "Start the interview session" in h.errors(sid)[-1]
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]

    async def test_refuses_an_unknown_interview_and_a_malformed_payload(self, h: Harness) -> None:
        h.reads.find_item_by_id.return_value = None
        a = h.connect("candidate-1", "a")
        await h.gateway.on_join(a, {"interviewId": INTERVIEW_ID})
        assert h.errors(a)

        b = h.connect("candidate-1", "b")
        await h.gateway.on_join(b, {"interviewId": "not-a-uuid", "extra": 1})
        assert h.errors(b)
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]


class TestRtcSignal:
    async def test_relays_a_valid_signal_stamped_with_the_sender(self, h: Harness) -> None:
        sid = await h.join("candidate-1")

        await h.gateway.on_signal(sid, OFFER)

        [relayed] = h.to_room("rtc:signal")
        assert relayed.args[1] == {"from": "candidate-1", **OFFER}
        assert relayed.kwargs["skip_sid"] == sid

    async def test_rejects_signals_from_a_socket_that_has_not_joined(self, h: Harness) -> None:
        sid = h.connect("candidate-1")
        await h.gateway.on_signal(sid, OFFER)
        assert h.errors(sid)
        assert h.to_room("rtc:signal") == []

    async def test_does_not_let_a_payload_pick_the_target_room(self, h: Harness) -> None:
        sid = await h.join("candidate-1")
        await h.gateway.on_signal(sid, {**OFFER, "interviewId": "some-other-room"})
        assert h.errors(sid)
        assert h.emitted("rtc:signal") == []

    async def test_rejects_an_invalid_payload(self, h: Harness) -> None:
        sid = await h.join("candidate-1")
        await h.gateway.on_signal(sid, {"description": {"type": "nope"}})
        assert h.errors(sid)
        assert h.emitted("rtc:signal") == []

    async def test_rate_limits_a_flooding_client(self, h: Harness) -> None:
        sid = await h.join("candidate-1")
        for _ in range(250):
            await h.gateway.on_signal(sid, {"candidate": {"candidate": "c"}})

        assert len(h.to_room("rtc:signal")) == SIGNAL_LIMIT
        assert "Too many" in h.errors(sid)[-1]

    async def test_stops_relaying_once_the_room_is_closed(self, h: Harness) -> None:
        sid = await h.join("candidate-1")
        h.members[ROOM].discard(sid)  # what handle_room_closed does
        await h.gateway.on_signal(sid, OFFER)
        assert h.emitted("rtc:signal") == []


class TestLeavingAndClosing:
    async def test_tells_the_room_when_a_participant_disconnects(self, h: Harness) -> None:
        sid = await h.join("candidate-1")

        await h.gateway.on_disconnect(sid)

        [left] = h.to_room("room:peer-left")
        assert left.args[1] == {"userId": "candidate-1"}
        assert sid not in h.members[ROOM]

    async def test_does_not_announce_anything_for_a_socket_that_never_joined(
        self, h: Harness
    ) -> None:
        sid = h.connect("candidate-1")
        await h.gateway.on_disconnect(sid)
        assert h.emitted("room:peer-left") == []

    async def test_room_leave_leaves_and_forgets_the_room(self, h: Harness) -> None:
        sid = await h.join("candidate-1")

        await h.gateway.on_leave(sid, None)

        assert sid not in h.members[ROOM]
        assert "interviewId" not in h.sessions[sid]
        assert "role" not in h.sessions[sid]

    async def test_closes_the_room_for_everyone_when_the_session_ends(self, h: Harness) -> None:
        candidate = await h.join("candidate-1")
        recruiter = await h.join("recruiter-1")

        await h.gateway.handle_room_closed(InterviewRoomClosedEvent(INTERVIEW_ID))

        [closed] = h.to_room("room:closed")
        assert closed.args[1] == {"interviewId": INTERVIEW_ID}
        assert candidate not in h.members[ROOM]
        assert recruiter not in h.members[ROOM]
