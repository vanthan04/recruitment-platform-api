from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus


@dataclass(kw_only=True)
class InterviewListItem:
    """An interview together with the context needed to authorize and display it.
    ``candidate_id`` / ``recruiter_id`` come from the DB relations
    (application.userId / job.postedById) — never from client input."""

    interview: InterviewSchedule
    job_id: str
    job_title: str
    candidate_id: str
    candidate_name: str | None
    recruiter_id: str
    application_status: str
    open_session_id: str | None = None
    """The session currently open (interview in progress), or None."""


@dataclass(frozen=True, kw_only=True)
class ListInterviewsFilter:
    user_id: str
    page: int
    limit: int
    status: InterviewStatus | None = None
    upcoming: bool | None = None
    """Active (SCHEDULED/RESCHEDULED) and not yet started, soonest first."""
    in_progress: bool | None = None
    """Only interviews with a session currently open."""


@dataclass(frozen=True)
class PaginatedInterviewItems:
    items: list[InterviewListItem]
    total: int


class IInterviewReadRepository(ABC):
    """Read side: cross-application, participant-scoped interview lookups."""

    @abstractmethod
    async def find_item_by_id(self, id: str) -> InterviewListItem | None: ...

    @abstractmethod
    async def find_for_participant(self, filter: ListInterviewsFilter) -> PaginatedInterviewItems:
        """Interviews where ``user_id`` is the candidate or the job-owning recruiter."""
