from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import delete, insert, select, update

from app.common.database.database import Database
from app.common.database.models import RefreshTokenModel
from app.common.utils.time import utcnow
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
    StoredRefreshToken,
)


class RefreshTokenSqlAlchemyRepository(IRefreshTokenRepositoryPort):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create(self, user_id: str, token_hash: str, expires_at: datetime) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                insert(RefreshTokenModel).values(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                    created_at=utcnow(),
                )
            )

    async def find_valid_by_hash(self, token_hash: str) -> StoredRefreshToken | None:
        async with self._db.session() as s:
            row = (
                await s.scalars(
                    select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
                )
            ).first()
        if row is None or row.revoked_at or row.expires_at < utcnow():
            return None
        return StoredRefreshToken(
            id=row.id,
            user_id=row.user_id,
            token_hash=row.token_hash,
            expires_at=row.expires_at,
            revoked_at=row.revoked_at,
        )

    async def revoke_by_hash(self, user_id: str, token_hash: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(RefreshTokenModel)
                .where(
                    RefreshTokenModel.user_id == user_id,
                    RefreshTokenModel.token_hash == token_hash,
                    RefreshTokenModel.revoked_at.is_(None),
                )
                .values(revoked_at=utcnow())
            )

    async def revoke_all_for_user(self, user_id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(RefreshTokenModel)
                .where(RefreshTokenModel.user_id == user_id, RefreshTokenModel.revoked_at.is_(None))
                .values(revoked_at=utcnow())
            )

    async def delete_expired(self, before: datetime) -> int:
        async with self._db.transaction() as s:
            result = await s.execute(
                delete(RefreshTokenModel).where(RefreshTokenModel.expires_at < before)
            )
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
