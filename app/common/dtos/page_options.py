from __future__ import annotations

from pydantic import Field

from app.common.dtos.base_dto import RequestDto


class PageOptionsDto(RequestDto):
    page: int = Field(1, ge=1)
    limit: int = Field(10, ge=1, le=50)
