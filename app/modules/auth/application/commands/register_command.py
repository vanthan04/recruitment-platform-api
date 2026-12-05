from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.security.passwords import hash_password
from app.common.utils.time import utcnow
from app.common.utils.token_hash import generate_verification_code, hash_token
from app.modules.auth.application.ports.auth_mail_service_port import (
    IAuthMailServicePort,
    SendMailOptions,
)
from app.modules.auth.application.ports.auth_user_repository_port import (
    CreateUserOptions,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)
from app.modules.auth.domain.exceptions.auth_exceptions import EmailAlreadyRegisteredException

logger = logging.getLogger("RegisterHandler")

EMAIL_VERIFICATION_TTL = timedelta(hours=24)


@dataclass(frozen=True)
class RegisterInput:
    email: str
    password: str
    full_name: str
    role: UserRole


class RegisterCommand(Command[dict]):
    def __init__(self, input: RegisterInput) -> None:
        self.input = input


@command_handler(RegisterCommand)
class RegisterHandler(ICommandHandler[RegisterCommand, dict]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        mail_service: IAuthMailServicePort,
        verification_token_repository: IVerificationTokenRepositoryPort,
    ) -> None:
        self._users = user_repository
        self._mail = mail_service
        self._verification_tokens = verification_token_repository

    async def execute(self, command: RegisterCommand) -> dict:
        dto = command.input
        if await self._users.exists_by_email(dto.email):
            raise EmailAlreadyRegisteredException()

        new_user = await self._users.save(
            CreateUserOptions(
                email=dto.email,
                password=await hash_password(dto.password),
                full_name=dto.full_name,
                role=dto.role,
                status=UserStatus.PENDING,
            )
        )

        verify_code = generate_verification_code()
        await self._verification_tokens.create(
            new_user.id,
            VerificationTokenType.EMAIL_VERIFICATION,
            hash_token(verify_code),
            utcnow() + EMAIL_VERIFICATION_TTL,
        )

        # The account and verification token are already committed at this
        # point: an SMTP failure here is a notification problem, not a reason
        # to report the registration itself as failed (the client would retry
        # a "failed" register, but exists_by_email would now reject it).
        try:
            await self._mail.send_email(
                SendMailOptions(
                    to=dto.email,
                    subject="Verify your account",
                    text=f"Your verification code is: {verify_code}",
                    html=f"<b>Your verification code is: {verify_code}</b>",
                )
            )
        except Exception:
            logger.exception("Failed to send verification email to %s", dto.email)

        return {"email": new_user.email}
