from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import ApplicationNoteModel, JobApplicationModel
from app.common.utils.time import utcnow


class ApplicationAnnotationSqlAlchemyRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_notes(self, application_id: str) -> list[ApplicationNoteModel]:
        stmt = (
            select(ApplicationNoteModel)
            .where(ApplicationNoteModel.application_id == application_id)
            .order_by(ApplicationNoteModel.created_at.desc())
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def find_note(self, id: str) -> ApplicationNoteModel | None:
        async with self._db.session() as s:
            return await s.get(ApplicationNoteModel, id)

    async def create_note(self, data: dict[str, Any]) -> ApplicationNoteModel:
        async with self._db.transaction() as s:
            note = ApplicationNoteModel(id=str(uuid.uuid4()), created_at=utcnow(), **data)
            s.add(note)
            await s.flush()
            return note

    async def delete_note(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(
                delete(ApplicationNoteModel).where(ApplicationNoteModel.id == id)
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Application note {id} not found")

    async def set_starred(self, application_id: str, starred_at: datetime | None) -> None:
        """Writes the star column alone, never the status (plus updatedAt, which
        Prisma's @updatedAt bumped on this update too)."""
        async with self._db.transaction() as s:
            result = await s.execute(
                update(JobApplicationModel)
                .where(JobApplicationModel.id == application_id)
                .values(starred_at=starred_at, updated_at=utcnow())
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Application {application_id} not found")

    async def find_starred_application_ids(self, application_ids: list[str]) -> list[str]:
        if not application_ids:
            return []
        stmt = select(JobApplicationModel.id).where(
            JobApplicationModel.id.in_(application_ids), JobApplicationModel.starred_at.is_not(None)
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())
