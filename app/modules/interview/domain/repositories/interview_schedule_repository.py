from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule


class IInterviewScheduleRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> InterviewSchedule | None: ...

    @abstractmethod
    async def find_by_application_id(self, job_application_id: str) -> list[InterviewSchedule]: ...

    @abstractmethod
    async def save(self, interview: InterviewSchedule) -> InterviewSchedule: ...

    @abstractmethod
    async def update(self, interview: InterviewSchedule) -> InterviewSchedule: ...

    @abstractmethod
    async def find_unreminded_starting_between(
        self, start: datetime, end: datetime, limit: int
    ) -> list[InterviewSchedule]:
        """Active (SCHEDULED/RESCHEDULED) interviews that start in ``(start, end]``
        and have not had their reminder sent, soonest first, at most ``limit``. A
        cheap superset — whether a reminder is actually due *now* is
        ``InterviewSchedule.is_reminder_due``."""

    @abstractmethod
    async def claim_reminder(self, id: str, scheduled_at: datetime, at: datetime) -> bool:
        """Atomically marks the reminder as sent, returning whether *this* caller
        won. Succeeds only if the interview is still active, still unreminded and
        still at the ``scheduled_at`` the caller looked at — so two overlapping
        instances can't both send, and a reschedule that lands in between is not
        swallowed (the new time stays eligible)."""
