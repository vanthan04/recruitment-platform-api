from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.common.database.database import Database
from app.common.database.models import ApplicationStatusHistoryModel
from app.common.utils.time import utcnow


class ApplicationStatusHistorySqlAlchemyRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create(self, data: dict[str, Any]) -> ApplicationStatusHistoryModel:
        async with self._db.transaction() as s:
            entry = ApplicationStatusHistoryModel(id=str(uuid.uuid4()), created_at=utcnow(), **data)
            s.add(entry)
            await s.flush()
            return entry

    async def find_by_application_id(
        self, application_id: str
    ) -> list[ApplicationStatusHistoryModel]:
        stmt = (
            select(ApplicationStatusHistoryModel)
            .where(ApplicationStatusHistoryModel.application_id == application_id)
            .order_by(ApplicationStatusHistoryModel.created_at.asc())
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())
