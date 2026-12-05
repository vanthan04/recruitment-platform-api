from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class CvResponseDto(ResponseModel):
    """Field order is the JSON key order the NestJS API produced. ``fileKey`` is
    left out on purpose: clients only ever get the presigned download URL."""

    id: str
    title: str
    original_name: str
    file_type: str
    mime_type: str
    file_size: int
    status: str
    created_at: datetime
    updated_at: datetime
    user_id: str


class DownloadCvResult(ResponseModel):
    url: str
    expires_at: datetime
