from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.modules.cv.domain.value_objects.cv_file_type import CvFileType
from app.modules.cv.domain.value_objects.cv_status import CvStatus


@dataclass(kw_only=True)
class Cv(BaseEntity):
    """CV aggregate root: a title plus an uploaded file's metadata.

    Only the read side is ported so far (what the application module needs);
    publish/unpublish/soft-delete arrive with the rest of the cv module."""

    title: str
    original_name: str
    file_type: CvFileType
    mime_type: str
    file_size: int
    file_key: str
    user_id: str
    status: CvStatus = CvStatus.PUBLISHED
    deleted_at: datetime | None = None

    @property
    def is_published(self) -> bool:
        return self.status == CvStatus.PUBLISHED

    @property
    def is_draft(self) -> bool:
        return self.status == CvStatus.DRAFT

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
