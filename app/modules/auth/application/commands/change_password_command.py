from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.common.security.passwords import compare_password, hash_password
from app.modules.auth.application.ports.auth_user_repository_port import (
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.auth.domain.exceptions.auth_exceptions import (
    InvalidOldPasswordException,
    UserNotFoundException,
)
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)


class ChangePasswordCommand(Command[dict]):
    def __init__(self, user_id: str, old_password: str, new_password: str) -> None:
        self.user_id = user_id
        self.old_password = old_password
        self.new_password = new_password


@command_handler(ChangePasswordCommand)
class ChangePasswordHandler(ICommandHandler[ChangePasswordCommand, dict]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        refresh_token_repository: IRefreshTokenRepositoryPort,
        event_bus: EventBus,
    ) -> None:
        self._users = user_repository
        self._refresh_tokens = refresh_token_repository
        self._events = event_bus

    async def execute(self, command: ChangePasswordCommand) -> dict:
        user = await self._users.find_by_id(command.user_id)
        if user is None:
            raise UserNotFoundException(command.user_id)

        # A social-only account has no password, so no old password can match it
        # (NestJS crashed with a 500 in bcrypt on a null hash here).
        if not user.password or not await compare_password(command.old_password, user.password):
            raise InvalidOldPasswordException()

        await self._users.save(
            CreateUserOptions(
                id=user.id, email=user.email, password=await hash_password(command.new_password)
            )
        )

        # A changed password is usually a reaction to a suspected compromise:
        # revoke every other session so a stolen refresh token stops working too.
        await self._refresh_tokens.revoke_all_for_user(command.user_id)
        self._events.emit(USER_SESSION_REVOKED_EVENT, UserSessionRevokedEvent(command.user_id))

        return {"message": "Password changed successfully"}
