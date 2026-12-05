from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class CategoryResponseDto(ResponseModel):
    id: str
    name: str
    slug: str
    created_at: datetime
    updated_at: datetime
