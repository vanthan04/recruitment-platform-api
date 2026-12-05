from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.common.config.settings import Settings
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.enums.user_status import UserStatus
from app.common.events.event_bus import EventBus
from app.common.security.jwt_service import InvalidTokenError, JwtService
from app.common.strategies.social_profile import SocialProfile
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.commands.change_password_command import ChangePasswordCommand
from app.modules.auth.application.commands.forgot_password_command import ForgotPasswordCommand
from app.modules.auth.application.commands.register_command import RegisterCommand, RegisterInput
from app.modules.auth.application.commands.reset_password_command import ResetPasswordCommand
from app.modules.auth.application.commands.social_login_command import SocialLoginCommand
from app.modules.auth.application.commands.verify_email_command import VerifyEmailCommand
from app.modules.auth.application.ports.auth_user_repository_port import IAuthUserRepositoryPort
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.auth.application.queries.login_query import LoginInput, LoginQuery
from app.modules.auth.domain.exceptions.auth_exceptions import (
    AccountBlockedException,
    EmailNotVerifiedException,
    InvalidOrExpiredExchangeCodeException,
    InvalidRefreshTokenException,
    RefreshTokenAccessDeniedException,
)
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)


class AuthService:
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        refresh_token_repository: IRefreshTokenRepositoryPort,
        oauth_login_code_repository: IOauthLoginCodeRepositoryPort,
        jwt_service: JwtService,
        settings: Settings,
        command_bus: CommandBus,
        query_bus: QueryBus,
        event_bus: EventBus,
    ) -> None:
        self._users = user_repository
        self._refresh_tokens = refresh_token_repository
        self._oauth_codes = oauth_login_code_repository
        self._jwt = jwt_service
        self._settings = settings
        self._command_bus = command_bus
        self._query_bus = query_bus
        self._events = event_bus

    async def register(self, input: RegisterInput) -> dict:
        return await self._command_bus.execute(RegisterCommand(input))

    async def login(self, input: LoginInput) -> dict:
        user = await self._query_bus.execute(LoginQuery(input))
        tokens = self.get_tokens(user.id, user.email, user.role)
        await self._store_refresh_token(user.id, tokens["refresh_token"])
        return tokens

    async def social_login(self, profile: SocialProfile, requested_role: str | None) -> dict:
        """Finds/links/creates the user and returns a one-time exchange code. No JWT
        is minted here (see exchange_social_code)."""
        return await self._command_bus.execute(SocialLoginCommand(profile, requested_role))

    async def exchange_social_code(self, code: str) -> dict:
        """Redeems a social-login exchange code for a real token pair: the only place
        a JWT is minted for a social login."""
        stored = await self._oauth_codes.find_valid_by_hash(hash_token(code))
        if stored is None:
            raise InvalidOrExpiredExchangeCodeException()
        await self._oauth_codes.mark_used(stored.id)

        user = await self._users.find_by_id(stored.user_id)
        if user is None:
            raise InvalidOrExpiredExchangeCodeException()
        self._ensure_active_account(user.status)

        tokens = self.get_tokens(user.id, user.email, user.role)
        await self._store_refresh_token(user.id, tokens["refresh_token"])
        return tokens

    async def verify_email(self, code: str) -> dict:
        return await self._command_bus.execute(VerifyEmailCommand(code))

    async def forgot_password(self, email: str) -> dict:
        return await self._command_bus.execute(ForgotPasswordCommand(email))

    async def reset_password(self, code: str, new_password: str) -> dict:
        return await self._command_bus.execute(ResetPasswordCommand(code, new_password))

    async def change_password(self, user_id: str, old_password: str, new_password: str) -> dict:
        return await self._command_bus.execute(
            ChangePasswordCommand(user_id, old_password, new_password)
        )

    async def logout(self, user_id: str, refresh_token: str) -> None:
        """Logout this device only: revokes just the session tied to the given refresh token."""
        await self._refresh_tokens.revoke_by_hash(user_id, hash_token(refresh_token))
        self._emit_session_revoked(user_id)

    async def logout_all(self, user_id: str) -> None:
        """Logout everywhere: revokes every active session for the user."""
        await self._refresh_tokens.revoke_all_for_user(user_id)
        self._emit_session_revoked(user_id)

    def _emit_session_revoked(self, user_id: str) -> None:
        # Realtime sockets authenticate once at handshake; without this a
        # logged-out user's socket keeps working until it disconnects on its
        # own. No per-device socket scoping exists, so even a single-device
        # logout drops every live socket for this user.
        self._events.emit(USER_SESSION_REVOKED_EVENT, UserSessionRevokedEvent(user_id))

    async def refresh_tokens(self, refresh_token: str) -> dict:
        try:
            payload = self._jwt.verify(refresh_token, secret=self._settings.jwt_refresh_secret)
        except InvalidTokenError:
            raise InvalidRefreshTokenException() from None

        user_id = payload.sub
        token_hash = hash_token(refresh_token)

        stored = await self._refresh_tokens.find_valid_by_hash(token_hash)
        if stored is None or stored.user_id != user_id:
            raise RefreshTokenAccessDeniedException()

        user = await self._users.find_by_id(user_id)
        if user is None:
            raise RefreshTokenAccessDeniedException()
        self._ensure_active_account(user.status)

        # Rotate: the old refresh token is single-use; revoke it before issuing a new pair.
        await self._refresh_tokens.revoke_by_hash(user_id, token_hash)

        tokens = self.get_tokens(user.id, user.email, user.role)
        await self._store_refresh_token(user.id, tokens["refresh_token"])
        return tokens

    @staticmethod
    def _ensure_active_account(status: UserStatus) -> None:
        """Re-checked on every refresh (and the social-login exchange) so a status
        change made after a token was issued takes effect as soon as the current
        short-lived access token expires, not only at the next full login."""
        if status == UserStatus.BLOCKED:
            raise AccountBlockedException()
        if status == UserStatus.PENDING:
            raise EmailNotVerifiedException()

    async def _store_refresh_token(self, user_id: str, refresh_token: str) -> None:
        # Reading back the `exp` of the token just signed (instead of re-deriving
        # a TTL) keeps the DB row's expiry from ever drifting from the JWT's own.
        exp = self._jwt.decode(refresh_token).exp
        expires_at = datetime.fromtimestamp(exp or 0, UTC).replace(tzinfo=None)
        await self._refresh_tokens.create(user_id, hash_token(refresh_token), expires_at)

    def get_tokens(self, user_id: str, email: str, role: str) -> dict:
        s = self._settings
        claims = {"sub": user_id, "email": email, "role": str(role)}
        access_token = self._jwt.sign(claims, secret=s.jwt_secret, expires_in=s.jwt_expiration)
        refresh_token = self._jwt.sign(
            # Random jti guarantees a unique token even when issued within the
            # same second for the same user (two devices logging in at once).
            {**claims, "jti": str(uuid.uuid4())},
            secret=s.jwt_refresh_secret,
            expires_in=s.jwt_refresh_expiration,
        )
        return {"access_token": access_token, "refresh_token": refresh_token}
