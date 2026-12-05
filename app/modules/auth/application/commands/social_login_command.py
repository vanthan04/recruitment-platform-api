from __future__ import annotations

import secrets
from datetime import timedelta

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.strategies.social_profile import SocialProfile
from app.common.utils.time import utcnow
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.ports.auth_user_repository_port import (
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
)

# Just long enough for the browser round-trip.
EXCHANGE_CODE_TTL = timedelta(seconds=60)


class SocialLoginCommand(Command[dict]):
    def __init__(self, profile: SocialProfile, requested_role: str | None = None) -> None:
        self.profile = profile
        self.requested_role = requested_role


@command_handler(SocialLoginCommand)
class SocialLoginHandler(ICommandHandler[SocialLoginCommand, dict]):
    """Finds/links/creates the user for a validated provider profile and returns a
    one-time exchange code. No JWT is minted here (see AuthService.exchange_social_code)."""

    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        oauth_login_code_repository: IOauthLoginCodeRepositoryPort,
    ) -> None:
        self._users = user_repository
        self._codes = oauth_login_code_repository

    async def execute(self, command: SocialLoginCommand) -> dict:
        profile = command.profile
        is_google = profile.provider == "GOOGLE"
        provider_field = "google_id" if is_google else "facebook_id"

        user = (
            await self._users.find_by_google_id(profile.provider_id)
            if is_google
            else await self._users.find_by_facebook_id(profile.provider_id)
        )

        if user is None:
            existing = await self._users.find_by_email(profile.email)
            if existing is not None:
                # Link this provider to the existing account; role/password untouched.
                user = await self._users.save(
                    CreateUserOptions(
                        id=existing.id,
                        email=existing.email,
                        **{provider_field: profile.provider_id},
                    )
                )
            else:
                # Whitelist: only CANDIDATE or RECRUITER for a new account, same
                # as public /auth/register. A spoofed `state` can never mint an ADMIN.
                role = (
                    UserRole.RECRUITER
                    if command.requested_role == UserRole.RECRUITER
                    else UserRole.CANDIDATE
                )
                user = await self._users.save(
                    CreateUserOptions(
                        email=profile.email,
                        full_name=profile.full_name,
                        role=role,
                        status=UserStatus.ACTIVE,  # the provider already verified the email
                        **{provider_field: profile.provider_id},
                    )
                )

        code = secrets.token_urlsafe(32)  # randomBytes(32).toString("base64url")
        await self._codes.create(user.id, hash_token(code), utcnow() + EXCHANGE_CODE_TTL)

        return {"code": code}
