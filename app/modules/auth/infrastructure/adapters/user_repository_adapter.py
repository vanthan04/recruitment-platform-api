from __future__ import annotations

from app.common.domain.unset import UNSET
from app.modules.auth.application.ports.auth_user_repository_port import (
    AuthUserRecord,
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.user.domain.entities.user import User
from app.modules.user.domain.repositories.user_repository import (
    IUserRepository,
    ProfilePatch,
    UserPatch,
)


def _to_record(user: User | None) -> AuthUserRecord | None:
    if user is None:
        return None
    return AuthUserRecord(
        id=user.id,
        email=user.email,
        password=user.password,
        role=user.role,
        status=user.status,
    )


class AuthUserAdapter(IAuthUserRepositoryPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def find_by_id(self, id: str) -> AuthUserRecord | None:
        return _to_record(await self._users.find_by_id(id))

    async def find_by_email(self, email: str) -> AuthUserRecord | None:
        return _to_record(await self._users.find_by_email(email))

    async def find_by_google_id(self, google_id: str) -> AuthUserRecord | None:
        return _to_record(await self._users.find_by_google_id(google_id))

    async def find_by_facebook_id(self, facebook_id: str) -> AuthUserRecord | None:
        return _to_record(await self._users.find_by_facebook_id(facebook_id))

    async def exists_by_email(self, email: str) -> bool:
        return await self._users.exists_by_email(email)

    async def save(self, data: CreateUserOptions) -> AuthUserRecord:
        # Auth's "full_name" maps to the user module's profile.full_name. `id`
        # must be forwarded: without it every update (verify email, change/reset
        # password) would become an INSERT colliding on the unique email.
        saved = await self._users.save(
            UserPatch(
                id=data.id,
                email=data.email,
                password=data.password,
                google_id=data.google_id,
                facebook_id=data.facebook_id,
                role=data.role,
                status=data.status,
                profile=(
                    ProfilePatch(full_name=data.full_name)
                    if data.full_name is not UNSET and data.full_name
                    else UNSET
                ),
            )
        )
        return _to_record(saved)  # type: ignore[return-value]
