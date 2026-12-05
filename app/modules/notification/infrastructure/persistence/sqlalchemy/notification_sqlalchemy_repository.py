from __future__ import annotations

from typing import Any

from sqlalchemy import func, select, update

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import NotificationModel
from app.common.utils.time import utcnow


class NotificationSqlAlchemyRepository:
    """Raw access to the notifications table (NotificationPrismaRepository in NestJS)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> NotificationModel | None:
        async with self._db.session() as s:
            return await s.get(NotificationModel, id)

    async def find_all_by_user_paginated(
        self, user_id: str, skip: int, take: int
    ) -> tuple[list[NotificationModel], int]:
        where = NotificationModel.user_id == user_id
        async with self._db.session() as s:
            rows = (
                await s.scalars(
                    select(NotificationModel)
                    .where(where)
                    .order_by(NotificationModel.created_at.desc())
                    .offset(skip)
                    .limit(take)
                )
            ).all()
            total = await s.scalar(select(func.count()).select_from(NotificationModel).where(where))
        return list(rows), total or 0

    async def create(self, data: dict[str, Any]) -> NotificationModel:
        async with self._db.transaction() as s:
            raw = NotificationModel(created_at=utcnow(), **data)
            s.add(raw)
            await s.flush()
            return raw

    async def update(self, id: str, data: dict[str, Any]) -> NotificationModel:
        async with self._db.transaction() as s:
            raw = await s.get(NotificationModel, id)
            if raw is None:
                raise RecordNotFoundError(f"Notification {id} not found")
            for name, value in data.items():
                if name != "id":
                    setattr(raw, name, value)
            await s.flush()
            return raw

    async def mark_all_as_read(self, user_id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(NotificationModel)
                .where(NotificationModel.user_id == user_id, NotificationModel.read_at.is_(None))
                .values(read_at=utcnow())
            )
