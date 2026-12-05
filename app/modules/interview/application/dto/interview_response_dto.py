from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class InterviewResponseDto(ResponseModel):
    id: str
    job_application_id: str
    scheduled_at: datetime
    duration_minutes: int | None
    location: str | None
    meeting_link: str | None
    use_room: bool
    note: str | None
    status: str
    created_by_id: str | None
    created_at: datetime
    updated_at: datetime
