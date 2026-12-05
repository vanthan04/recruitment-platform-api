from __future__ import annotations

from app.modules.chat.application.ports.user_lookup_port import (
    ChatUserLookupResult,
    IChatUserLookupPort,
)
from app.modules.user.domain.entities.user import User
from app.modules.user.domain.repositories.user_repository import IUserRepository


def _to_result(user: User) -> ChatUserLookupResult:
    profile = user.profile
    return ChatUserLookupResult(
        id=user.id,
        # `profile?.fullName ?? email`: only a missing name falls back.
        full_name=profile.full_name if profile and profile.full_name is not None else user.email,
        avatar_url=profile.avatar_url if profile else None,
        role=str(user.role.value if hasattr(user.role, "value") else user.role),
    )


class ChatUserLookupAdapter(IChatUserLookupPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def find_by_id(self, user_id: str) -> ChatUserLookupResult | None:
        user = await self._users.find_by_id_with_profile(user_id)
        return _to_result(user) if user else None

    async def find_many_by_ids(self, user_ids: list[str]) -> dict[str, ChatUserLookupResult]:
        users = await self._users.find_many_by_ids_with_profile(list(dict.fromkeys(user_ids)))
        return {user.id: _to_result(user) for user in users}
