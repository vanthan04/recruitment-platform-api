"""Emitted once an interview's room can no longer be used: its session was
ended, or the interview itself reached COMPLETED / CANCELLED / NO_SHOW (which
ends any open session). Emitted by the repositories that persist those changes,
so every code path is covered without each command handler having to remember
it. The signaling gateway listens and tells whoever is still connected."""

from __future__ import annotations

from dataclasses import dataclass

INTERVIEW_ROOM_CLOSED_EVENT = "interview.room.closed"


@dataclass(frozen=True)
class InterviewRoomClosedEvent:
    interview_id: str
