"""Signaling for the interview video room over Socket.IO, namespace ``/rtc`` —
port of interview-room.gateway.ts.

Self-hosted WebRTC (see P2pRoomProvider): the gateway only authorizes and
relays, media never touches the server. Authorization mirrors the REST side — a
socket may enter a room only as the candidate or the job-owning recruiter of
that interview, only for an interview that uses the room, and only while a
session is open. Because only those two people can pass that check, a room can
never hold a third party.

Client -> server: ``room:join {interviewId}``, ``rtc:signal {description|candidate}``,
``room:leave``. Server -> client: ``room:joined``, ``room:peer-joined``,
``room:peer-left``, ``rtc:signal {from, ...}``, ``room:replaced``, ``room:closed``,
``room:error``.
"""

from __future__ import annotations

import logging
from typing import Any

from app.common.config.settings import Settings
from app.common.events.event_bus import EventBus
from app.common.realtime.gateway import Gateway, subscribe
from app.common.security.jwt_service import JwtService
from app.modules.chat.infrastructure.gateways.ws_auth import authenticate_socket
from app.modules.chat.infrastructure.gateways.ws_validate import (
    get_safe_error_message,
    validate_ws_payload,
)
from app.modules.interview.application.utils.interview_participant import (
    resolve_interview_participant,
)
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewNotFoundException,
    InterviewRoomNotEnabledException,
    InterviewSessionNotOpenException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)
from app.modules.interview.infrastructure.events.interview_room_closed_event import (
    INTERVIEW_ROOM_CLOSED_EVENT,
    InterviewRoomClosedEvent,
)
from app.modules.interview.infrastructure.rtc.signal import parse_signal_payload
from app.modules.interview.infrastructure.rtc.sliding_window_limiter import (
    SlidingWindowLimiter,
)
from app.modules.interview.presentation.dtos.interview_dtos import RoomJoinWsDto
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)

logger = logging.getLogger("InterviewRoomGateway")

RTC_NAMESPACE = "/rtc"

# A handshake produces a few dozen ICE candidates; this leaves ample headroom
# for renegotiation while bounding a misbehaving client.
SIGNAL_LIMIT = 200
SIGNAL_WINDOW_MS = 10_000


def user_room(user_id: str) -> str:
    return f"user:{user_id}"


def room_name(interview_id: str) -> str:
    return f"interview-room:{interview_id}"


class InterviewRoomGateway(Gateway):
    namespace_path = RTC_NAMESPACE

    def __init__(
        self,
        settings: Settings,
        jwt_service: JwtService,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
    ) -> None:
        super().__init__()
        self._settings = settings
        self._jwt = jwt_service
        self._reads = read_repository
        self._sessions = session_repository
        self._signal_limiter = SlidingWindowLimiter(SIGNAL_LIMIT, SIGNAL_WINDOW_MS)

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(USER_SESSION_REVOKED_EVENT, self.handle_session_revoked)
        event_bus.on(INTERVIEW_ROOM_CLOSED_EVENT, self.handle_room_closed)

    # ─── Socket state ────────────────────────────────────────
    # Per-socket data (Nest's ``client.data``) lives in the Socket.IO session:
    # ``userId`` from the handshake, ``interviewId``/``role`` while in a room.

    def room_sids(self, room: str) -> list[str]:
        """``server.in(room).fetchSockets()`` (this process only — see SlidingWindowLimiter)."""
        return [sid for sid, _ in self.server.manager.get_participants(self.namespace, room)]

    def in_room(self, sid: str, room: str) -> bool:
        """``client.rooms.has(room)``."""
        return room in (self.rooms(sid) or [])

    # ─── Connection lifecycle ────────────────────────────────

    async def on_connect(self, sid: str, environ: dict[str, Any], auth: Any = None) -> bool:
        try:
            user = authenticate_socket(
                self._jwt, self._settings.jwt_secret, environ.get("HTTP_COOKIE")
            )
            await self.save_session(sid, {"userId": user.id})
            await self.enter_room(sid, user_room(user.id))
        except Exception as error:
            logger.debug("RTC handshake rejected: %s", error)
            await self.emit("room:error", {"message": "Unauthorized"}, to=sid)
            return False  # the server then disconnects the socket
        return True

    async def on_disconnect(self, sid: str, reason: Any = None) -> None:
        await self._leave_current_room(sid)
        self._signal_limiter.clear(sid)

    async def handle_session_revoked(self, event: UserSessionRevokedEvent) -> None:
        """Logout / admin block: a standing socket makes no REST call that would notice."""
        await self.disconnect_room(user_room(event.user_id))

    async def handle_room_closed(self, event: InterviewRoomClosedEvent) -> None:
        """Session ended, or the interview finished/cancelled: tell whoever is still connected."""
        room = room_name(event.interview_id)
        await self.emit("room:closed", {"interviewId": event.interview_id}, room=room)
        for sid in self.room_sids(room):
            await self.leave_room(sid, room)

    # ─── Client events ───────────────────────────────────────

    @subscribe("room:join")
    async def on_join(self, sid: str, raw: Any) -> None:
        data = await self.get_session(sid)
        user_id = data.get("userId")
        try:
            interview_id = validate_ws_payload(RoomJoinWsDto, raw).interview_id

            item = await self._reads.find_item_by_id(interview_id)
            if item is None:
                raise InterviewNotFoundException(interview_id)
            role = resolve_interview_participant(item, user_id)  # type: ignore[arg-type]
            if not item.interview.use_room:
                raise InterviewRoomNotEnabledException()
            session = await self._sessions.find_open_by_interview_id(interview_id)
            if session is None:
                raise InterviewSessionNotOpenException()

            await self._join(sid, user_id, interview_id, role, session.id)  # type: ignore[arg-type]
        except Exception as error:
            logger.debug("room:join rejected: %s", error)
            await self.emit("room:error", {"message": get_safe_error_message(error)}, to=sid)

    async def _join(
        self, sid: str, user_id: str, interview_id: str, role: str, session_id: str
    ) -> None:
        # Joining another room from this socket must not leave a stale presence behind.
        data = await self.get_session(sid)
        if data.get("interviewId") and data["interviewId"] != interview_id:
            await self._leave_current_room(sid)

        room = room_name(interview_id)
        present = [(other, await self.get_session(other)) for other in self.room_sids(room)]

        # One live socket per user: a second tab/device takes over, the first is told.
        for other, other_data in present:
            if other_data.get("userId") == user_id and other != sid:
                await self.emit("room:replaced", {"interviewId": interview_id}, to=other)
                await self.leave_room(other, room)
        peers = [
            _without_none({"userId": d.get("userId"), "role": d.get("role")})
            for _, d in present
            if d.get("userId") != user_id
        ]

        data = await self.get_session(sid)
        await self.save_session(sid, {**data, "interviewId": interview_id, "role": role})
        await self.enter_room(sid, room)

        await self.emit(
            "room:joined",
            {"interviewId": interview_id, "sessionId": session_id, "role": role, "peers": peers},
            to=sid,
        )
        await self.emit(
            "room:peer-joined", {"userId": user_id, "role": role}, room=room, skip_sid=sid
        )

    @subscribe("rtc:signal")
    async def on_signal(self, sid: str, raw: Any) -> None:
        data = await self.get_session(sid)
        interview_id = data.get("interviewId")
        # Authority is Socket.IO room membership, not anything the client sends:
        # the target room is never taken from the payload.
        if not interview_id or not self.in_room(sid, room_name(interview_id)):
            await self.emit("room:error", {"message": "You are not in a room"}, to=sid)
            return
        if not self._signal_limiter.try_consume(sid):
            await self.emit("room:error", {"message": "Too many signals — slow down"}, to=sid)
            return
        try:
            payload = parse_signal_payload(raw)
        except Exception as error:
            await self.emit("room:error", {"message": get_safe_error_message(error)}, to=sid)
            return
        await self.emit(
            "rtc:signal",
            {"from": data.get("userId"), **payload},
            room=room_name(interview_id),
            skip_sid=sid,
        )

    @subscribe("room:leave")
    async def on_leave(self, sid: str, raw: Any) -> None:
        await self._leave_current_room(sid)

    async def _leave_current_room(self, sid: str) -> None:
        data = await self.get_session(sid)
        interview_id = data.get("interviewId")
        if not interview_id:
            return
        room = room_name(interview_id)
        if self.in_room(sid, room):
            await self.emit(
                "room:peer-left", {"userId": data.get("userId")}, room=room, skip_sid=sid
            )
            await self.leave_room(sid, room)
        await self.save_session(
            sid, {k: v for k, v in data.items() if k not in ("interviewId", "role")}
        )


def _without_none(payload: dict[str, Any]) -> dict[str, Any]:
    """``undefined`` properties are dropped by JSON.stringify on the Nest side."""
    return {k: v for k, v in payload.items() if v is not None}
