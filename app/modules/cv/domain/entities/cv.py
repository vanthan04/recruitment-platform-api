from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.cv.domain.exceptions.cv_exceptions import (
    CvAlreadyDeletedException,
    CvAlreadyDraftException,
    CvAlreadyPublishedException,
    CvNotDeletedException,
    CvOwnershipException,
    CvTitleRequiredException,
)
from app.modules.cv.domain.value_objects.cv_file_type import CvFileType
from app.modules.cv.domain.value_objects.cv_status import CvStatus


@dataclass(kw_only=True)
class Cv(BaseEntity):
    """CV aggregate root, file-only: a title plus an uploaded file's metadata.
    There is no CV builder content (experience/education/skills)."""

    title: str
    original_name: str
    file_type: CvFileType
    mime_type: str
    file_size: int
    file_key: str
    user_id: str
    status: CvStatus = CvStatus.PUBLISHED
    deleted_at: datetime | None = None

    # ─── Business logic ──────────────────────────────────

    def publish(self) -> None:
        if self.status == CvStatus.PUBLISHED:
            raise CvAlreadyPublishedException()
        self.status = CvStatus.PUBLISHED

    def unpublish(self) -> None:
        if self.status == CvStatus.DRAFT:
            raise CvAlreadyDraftException()
        self.status = CvStatus.DRAFT

    def soft_delete(self) -> None:
        if self.deleted_at:
            raise CvAlreadyDeletedException()
        self.deleted_at = utcnow()

    def restore(self) -> None:
        if not self.deleted_at:
            raise CvNotDeletedException()
        self.deleted_at = None

    def ensure_owner(self, user_id: str) -> None:
        if self.user_id != user_id:
            raise CvOwnershipException()

    def update_title(self, title: str | None) -> None:
        if not title or not title.strip():
            raise CvTitleRequiredException()
        self.title = title.strip()

    @property
    def is_published(self) -> bool:
        return self.status == CvStatus.PUBLISHED

    @property
    def is_draft(self) -> bool:
        return self.status == CvStatus.DRAFT

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
