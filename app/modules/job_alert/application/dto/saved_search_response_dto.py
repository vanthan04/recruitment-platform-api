from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class SavedSearchResponseDto(ResponseModel):
    id: str
    keyword: str | None
    location: str | None
    category_id: str | None
    employment_type: str | None
    work_mode: str | None
    created_at: datetime
