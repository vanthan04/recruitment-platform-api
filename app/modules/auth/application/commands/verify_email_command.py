from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.user_status import UserStatus
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.ports.auth_user_repository_port import (
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)
from app.modules.auth.domain.exceptions.auth_exceptions import InvalidVerificationCodeException


class VerifyEmailCommand(Command[dict]):
    def __init__(self, code: str) -> None:
        self.code = code


@command_handler(VerifyEmailCommand)
class VerifyEmailHandler(ICommandHandler[VerifyEmailCommand, dict]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        verification_token_repository: IVerificationTokenRepositoryPort,
    ) -> None:
        self._users = user_repository
        self._verification_tokens = verification_token_repository

    async def execute(self, command: VerifyEmailCommand) -> dict:
        token = await self._verification_tokens.find_valid_by_hash_and_type(
            hash_token(command.code), VerificationTokenType.EMAIL_VERIFICATION
        )
        if token is None:
            raise InvalidVerificationCodeException()

        user = await self._users.find_by_id(token.user_id)
        if user is None:
            raise InvalidVerificationCodeException()

        await self._verification_tokens.mark_used(token.id)
        await self._users.save(
            CreateUserOptions(id=user.id, email=user.email, status=UserStatus.ACTIVE)
        )

        return {"message": "Account verified successfully"}
