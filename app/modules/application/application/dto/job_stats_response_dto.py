from __future__ import annotations

from app.common.dtos.base_dto import ResponseModel


class JobStatsResponseDto(ResponseModel):
    job_id: str
    view_count: int
    total_applications: int
    applied: int
    screening: int
    shortlisted: int
    interview: int
    offer: int
    hired: int
    rejected: int
    withdrawn: int
