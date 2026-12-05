from __future__ import annotations

from app.modules.job_alert.application.ports.user_lookup_port import (
    IJobAlertUserLookupPort,
    UserEmailLookupResult,
)
from app.modules.user.domain.repositories.user_repository import IUserRepository


class JobAlertUserLookupAdapter(IJobAlertUserLookupPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def find_by_id(self, user_id: str) -> UserEmailLookupResult | None:
        user = await self._users.find_by_id(user_id)
        return UserEmailLookupResult(email=user.email) if user else None
