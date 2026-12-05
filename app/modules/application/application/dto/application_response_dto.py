from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class ApplicationCandidateSummaryDto(ResponseModel):
    id: str
    full_name: str
    avatar_url: str | None


class ApplicationResponseDto(ResponseModel):
    """Field order is the JSON key order the NestJS API produced."""

    id: str
    status: str
    cover_letter: str | None
    user_id: str
    job_id: str
    # None once the CV used to apply has been purged.
    cv_id: str | None
    created_at: datetime
    updated_at: datetime
    # Set by ListApplicationsByJobHandler (recruiter view) only; left unset
    # (so omitted from the JSON) on candidate-scoped responses.
    candidate: ApplicationCandidateSummaryDto | None = None


class RecruiterApplicationDto(ApplicationResponseDto):
    """An application as its job's recruiter sees it: the shared shape plus the
    recruiter-private star. Only ListApplicationsByJobHandler produces it."""

    is_starred: bool
