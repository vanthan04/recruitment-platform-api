from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.interview.application.ports.interview_room_provider_port import (
    IInterviewRoomProvider,
    RoomJoinInfo,
    RoomParticipantContext,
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


@dataclass(frozen=True, kw_only=True)
class RoomJoinResult:
    session_id: str
    """The open session this room visit belongs to."""
    join: RoomJoinInfo

    def to_dict(self) -> dict[str, Any]:
        return {"sessionId": self.session_id, "join": self.join.to_dict()}


class GetRoomJoinInfoQuery(Query[RoomJoinResult]):
    def __init__(self, requester_id: str, interview_id: str) -> None:
        self.requester_id = requester_id
        self.interview_id = interview_id


@query_handler(GetRoomJoinInfoQuery)
class GetRoomJoinInfoHandler(IQueryHandler[GetRoomJoinInfoQuery, RoomJoinResult]):
    """Credentials for entering an interview's video room. Only the candidate and
    the job-owning recruiter, only for an interview that uses the room, and only
    while a session is open (the session is the "room is live" switch)."""

    def __init__(
        self,
        read_repository: IInterviewReadRepository,
        session_repository: IInterviewSessionRepository,
        room_provider: IInterviewRoomProvider,
    ) -> None:
        self._reads = read_repository
        self._sessions = session_repository
        self._rooms = room_provider

    async def execute(self, query: GetRoomJoinInfoQuery) -> RoomJoinResult:
        item = await self._reads.find_item_by_id(query.interview_id)
        if item is None:
            raise InterviewNotFoundException(query.interview_id)

        role = resolve_interview_participant(item, query.requester_id)
        if not item.interview.use_room:
            raise InterviewRoomNotEnabledException()

        session = await self._sessions.find_open_by_interview_id(query.interview_id)
        if session is None:
            raise InterviewSessionNotOpenException()

        join = await self._rooms.issue_join_info(
            RoomParticipantContext(
                interview_id=query.interview_id, user_id=query.requester_id, role=role
            )
        )
        return RoomJoinResult(session_id=session.id, join=join)
