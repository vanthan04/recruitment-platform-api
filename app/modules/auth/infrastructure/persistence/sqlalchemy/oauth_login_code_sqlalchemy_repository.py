from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import insert, select, update

from app.common.database.database import Database
from app.common.database.models import OauthLoginCodeModel
from app.common.utils.time import utcnow
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
    StoredOauthLoginCode,
)


class OauthLoginCodeSqlAlchemyRepository(IOauthLoginCodeRepositoryPort):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create(self, user_id: str, code_hash: str, expires_at: datetime) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                insert(OauthLoginCodeModel).values(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    code_hash=code_hash,
                    expires_at=expires_at,
                    created_at=utcnow(),
                )
            )

    async def find_valid_by_hash(self, code_hash: str) -> StoredOauthLoginCode | None:
        async with self._db.session() as s:
            row = (
                await s.scalars(
                    select(OauthLoginCodeModel).where(OauthLoginCodeModel.code_hash == code_hash)
                )
            ).first()
        if row is None or row.used_at or row.expires_at < utcnow():
            return None
        return StoredOauthLoginCode(
            id=row.id,
            user_id=row.user_id,
            code_hash=row.code_hash,
            expires_at=row.expires_at,
            used_at=row.used_at,
        )

    async def mark_used(self, id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(OauthLoginCodeModel)
                .where(OauthLoginCodeModel.id == id)
                .values(used_at=utcnow())
            )
