from __future__ import annotations

from datetime import datetime

from app.common.database.models import ApplicationNoteModel
from app.modules.application.domain.repositories.application_annotation_repository import (
    ApplicationNoteRecord,
    CreateApplicationNoteInput,
    IApplicationAnnotationRepository,
)
from app.modules.application.infrastructure.persistence.sqlalchemy.application_annotation_sqlalchemy_repository import (  # noqa: E501
    ApplicationAnnotationSqlAlchemyRepository,
)


def _to_record(raw: ApplicationNoteModel) -> ApplicationNoteRecord:
    return ApplicationNoteRecord(
        id=raw.id,
        application_id=raw.application_id,
        author_id=raw.author_id,
        content=raw.content,
        created_at=raw.created_at,
    )


class ApplicationAnnotationInfraRepository(IApplicationAnnotationRepository):
    def __init__(self, annotation_sqlalchemy: ApplicationAnnotationSqlAlchemyRepository) -> None:
        self._annotations = annotation_sqlalchemy

    async def find_notes(self, application_id: str) -> list[ApplicationNoteRecord]:
        return [_to_record(r) for r in await self._annotations.find_notes(application_id)]

    async def find_note(self, note_id: str) -> ApplicationNoteRecord | None:
        raw = await self._annotations.find_note(note_id)
        return _to_record(raw) if raw else None

    async def create_note(self, input: CreateApplicationNoteInput) -> ApplicationNoteRecord:
        raw = await self._annotations.create_note(
            {
                "application_id": input.application_id,
                "author_id": input.author_id,
                "content": input.content,
            }
        )
        return _to_record(raw)

    async def delete_note(self, note_id: str) -> None:
        await self._annotations.delete_note(note_id)

    async def set_starred(self, application_id: str, starred_at: datetime | None) -> None:
        await self._annotations.set_starred(application_id, starred_at)

    async def find_starred_application_ids(self, application_ids: list[str]) -> set[str]:
        return set(await self._annotations.find_starred_application_ids(application_ids))
