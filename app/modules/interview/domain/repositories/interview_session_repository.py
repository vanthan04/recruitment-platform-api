from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.interview.domain.entities.interview_session import InterviewSession


class IInterviewSessionRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> InterviewSession | None: ...

    @abstractmethod
    async def find_by_interview_id(self, interview_id: str) -> list[InterviewSession]:
        """Newest first."""

    @abstractmethod
    async def find_open_by_interview_id(self, interview_id: str) -> InterviewSession | None: ...

    @abstractmethod
    async def save(self, session: InterviewSession) -> InterviewSession:
        """Raises InterviewSessionAlreadyOpenException if another open session for
        the same interview won a concurrent start (DB partial unique index)."""

    @abstractmethod
    async def update(self, session: InterviewSession) -> InterviewSession: ...
