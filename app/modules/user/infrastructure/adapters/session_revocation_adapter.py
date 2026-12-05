from __future__ import annotations

from sqlalchemy import update

from app.common.database.database import Database
from app.common.database.models import RefreshTokenModel
from app.common.utils.time import utcnow
from app.modules.user.application.ports.session_revocation_port import ISessionRevocationPort


class SessionRevocationAdapter(ISessionRevocationPort):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def revoke_all_for_user(self, user_id: str) -> None:
        async with self._db.transaction() as s:
            await s.execute(
                update(RefreshTokenModel)
                .where(RefreshTokenModel.user_id == user_id, RefreshTokenModel.revoked_at.is_(None))
                .values(revoked_at=utcnow())
            )
