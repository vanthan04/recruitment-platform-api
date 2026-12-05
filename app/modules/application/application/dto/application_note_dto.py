from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.modules.application.domain.repositories.application_annotation_repository import (
    ApplicationNoteRecord,
)


class ApplicationNoteDto(ResponseModel):
    id: str
    content: str
    # None once the author's account has been deleted.
    author_id: str | None
    created_at: datetime

    @staticmethod
    def from_record(record: ApplicationNoteRecord) -> ApplicationNoteDto:
        return ApplicationNoteDto(
            id=record.id,
            content=record.content,
            author_id=record.author_id,
            created_at=record.created_at,
        )
