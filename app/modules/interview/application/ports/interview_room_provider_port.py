from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewViewerRole,
)


@dataclass(frozen=True, kw_only=True)
class IceServer:
    urls: list[str]
    username: str | None = None
    credential: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Unset username/credential are left out (``undefined``), as on the Nest side."""
        out: dict[str, Any] = {"urls": list(self.urls)}
        if self.username is not None:
            out["username"] = self.username
        if self.credential is not None:
            out["credential"] = self.credential
        return out


@dataclass(frozen=True, kw_only=True)
class RoomJoinInfo:
    """What a participant's browser needs to enter the video room. Discriminated on
    ``provider``: the frontend picks its RoomClient implementation from it. To
    support a hosted service (LiveKit, Daily, ...), add a variant, an adapter
    implementing IInterviewRoomProvider, and a matching frontend RoomClient —
    nothing else in the interview module changes."""

    provider: Literal["p2p"]
    ice_servers: list[IceServer]

    def to_dict(self) -> dict[str, Any]:
        return {"provider": self.provider, "iceServers": [s.to_dict() for s in self.ice_servers]}


@dataclass(frozen=True, kw_only=True)
class RoomParticipantContext:
    interview_id: str
    user_id: str
    role: InterviewViewerRole


class IInterviewRoomProvider(ABC):
    """Port for the video technology behind an interview room. The caller has
    already verified the participant, the interview and the open session — the
    provider only turns that into join credentials."""

    @abstractmethod
    async def issue_join_info(self, ctx: RoomParticipantContext) -> RoomJoinInfo: ...
