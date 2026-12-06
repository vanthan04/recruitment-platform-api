from __future__ import annotations

from app.modules.application.application.ports.user_lookup_port import (
    ApplicationCandidateContact,
    ApplicationUserLookupResult,
    IApplicationUserLookupPort,
)
from app.modules.user.domain.entities.user import User
from app.modules.user.domain.repositories.user_repository import IUserRepository


class ApplicationUserLookupAdapter(IApplicationUserLookupPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def find_by_id(self, user_id: str) -> ApplicationUserLookupResult | None:
        user = await self._users.find_by_id_with_profile(user_id)
        return _to_result(user) if user else None

    async def find_many_by_ids(self, user_ids: list[str]) -> dict[str, ApplicationUserLookupResult]:
        users = await self._users.find_many_by_ids_with_profile(list(dict.fromkeys(user_ids)))
        return {user.id: _to_result(user) for user in users}

    async def find_contact_by_id(self, user_id: str) -> ApplicationCandidateContact | None:
        user = await self._users.find_by_id_with_profile(user_id)
        if user is None:
            return None
        return ApplicationCandidateContact(
            id=user.id, email=user.email, full_name=_to_result(user).full_name
        )


def _to_result(user: User) -> ApplicationUserLookupResult:
    profile = user.profile
    return ApplicationUserLookupResult(
        id=user.id,
        # `profile?.fullName ?? email`: only a missing name falls back.
        full_name=profile.full_name if profile and profile.full_name is not None else user.email,
        avatar_url=profile.avatar_url if profile else None,
    )
