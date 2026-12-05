from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class BookmarkResponseDto(ResponseModel):
    id: str
    user_id: str
    job_id: str
    created_at: datetime


class ToggleBookmarkResultDto(ResponseModel):
    bookmarked: bool
