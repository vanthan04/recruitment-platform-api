from __future__ import annotations

from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewViewerRole,
)
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewAccessNotAllowedException,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    InterviewListItem,
)


def resolve_interview_participant(item: InterviewListItem, user_id: str) -> InterviewViewerRole:
    """The requester's role in this interview, or raises. Candidate and
    job-owning recruiter are derived from the DB relations carried by the item
    (application.userId / job.postedById) — never from client input."""
    if item.candidate_id == user_id:
        return "CANDIDATE"
    if item.recruiter_id == user_id:
        return "RECRUITER"
    raise InterviewAccessNotAllowedException()
