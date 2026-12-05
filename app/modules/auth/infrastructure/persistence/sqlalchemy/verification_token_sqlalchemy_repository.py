from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import delete, insert, or_, select, update

from app.common.database.database import Database
from app.common.database.models import VerificationTokenModel
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.utils.time import utcnow
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
    StoredVerificationToken,
)


class VerificationTokenSqlAlchemyRepository(IVerificationTokenRepositoryPort):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create(
        self, user_id: str, type: VerificationTokenType, token_hash: str, expires_at: datetime
    ) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                insert(VerificationTokenModel).values(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    type=type,
                    token_hash=token_hash,
                    expires_at=expires_at,
                    created_at=utcnow(),
                )
            )

    async def find_valid_by_hash_and_type(
        self, token_hash: str, type: VerificationTokenType
    ) -> StoredVerificationToken | None:
        async with self._db.session() as s:
            row = (
                await s.scalars(
                    select(VerificationTokenModel).where(
                        VerificationTokenModel.token_hash == token_hash
                    )
                )
            ).first()
        if row is None or row.type != type or row.used_at or row.expires_at < utcnow():
            return None
        return StoredVerificationToken(
            id=row.id,
            user_id=row.user_id,
            type=row.type,
            token_hash=row.token_hash,
            expires_at=row.expires_at,
            used_at=row.used_at,
        )

    async def mark_used(self, id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(VerificationTokenModel)
                .where(VerificationTokenModel.id == id)
                .values(used_at=utcnow())
            )

    async def delete_expired_or_used(self, before: datetime) -> int:
        async with self._db.transaction() as s:
            result = await s.execute(
                delete(VerificationTokenModel).where(
                    or_(
                        VerificationTokenModel.expires_at < before,
                        VerificationTokenModel.used_at.is_not(None),
                    )
                )
            )
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
