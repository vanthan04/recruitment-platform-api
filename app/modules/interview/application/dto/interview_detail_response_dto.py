from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.common.dtos.base_dto import ResponseModel
from app.modules.interview.application.dto.interview_response_dto import InterviewResponseDto

InterviewViewerRole = Literal["CANDIDATE", "RECRUITER"]


class InterviewDetailResponseDto(InterviewResponseDto):
    """An interview plus the context a list/detail screen needs."""

    job_id: str
    job_title: str
    candidate_id: str
    candidate_name: str | None
    viewer_role: InterviewViewerRole
    """The requester's role in this interview."""
    in_progress: bool
    """A session is open right now."""


class InterviewSessionResponseDto(ResponseModel):
    id: str
    interview_id: str
    started_at: datetime
    ended_at: datetime | None
    started_by_id: str | None
    monitoring_consent_at: datetime | None
    """When the candidate opted in to AI monitoring in this session; None = not monitored."""
    status: Literal["IN_PROGRESS", "ENDED"]
    """IN_PROGRESS while ended_at is None, otherwise ENDED."""
