from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.events.event_bus import EventBus
from app.common.security.passwords import hash_password
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.ports.auth_user_repository_port import (
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)
from app.modules.auth.domain.exceptions.auth_exceptions import InvalidVerificationCodeException
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)


class ResetPasswordCommand(Command[dict]):
    def __init__(self, code: str, new_password: str) -> None:
        self.code = code
        self.new_password = new_password


@command_handler(ResetPasswordCommand)
class ResetPasswordHandler(ICommandHandler[ResetPasswordCommand, dict]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        verification_token_repository: IVerificationTokenRepositoryPort,
        refresh_token_repository: IRefreshTokenRepositoryPort,
        event_bus: EventBus,
    ) -> None:
        self._users = user_repository
        self._verification_tokens = verification_token_repository
        self._refresh_tokens = refresh_token_repository
        self._events = event_bus

    async def execute(self, command: ResetPasswordCommand) -> dict:
        token = await self._verification_tokens.find_valid_by_hash_and_type(
            hash_token(command.code), VerificationTokenType.PASSWORD_RESET
        )
        if token is None:
            raise InvalidVerificationCodeException()

        user = await self._users.find_by_id(token.user_id)
        if user is None:
            raise InvalidVerificationCodeException()

        await self._verification_tokens.mark_used(token.id)
        await self._users.save(
            CreateUserOptions(
                id=user.id, email=user.email, password=await hash_password(command.new_password)
            )
        )

        # Forgot-password is a common recovery-after-compromise path: revoke
        # every existing session rather than leaving a possibly-stolen one alive.
        await self._refresh_tokens.revoke_all_for_user(user.id)
        self._events.emit(USER_SESSION_REVOKED_EVENT, UserSessionRevokedEvent(user.id))

        return {"message": "Password has been changed successfully"}
