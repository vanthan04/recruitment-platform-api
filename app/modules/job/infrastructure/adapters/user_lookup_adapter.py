from __future__ import annotations

from app.modules.job.application.ports.user_lookup_port import IUserLookupPort
from app.modules.user.domain.repositories.user_repository import IUserRepository


class UserLookupAdapter(IUserLookupPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def get_recruiter_company_id(self, user_id: str) -> str | None:
        user = await self._users.find_by_id(user_id)
        return user.company_id if user else None
