from __future__ import annotations

import logging
from datetime import timedelta

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.verification_token_type import VerificationTokenType
from app.common.utils.time import utcnow
from app.common.utils.token_hash import generate_verification_code, hash_token
from app.modules.auth.application.ports.auth_mail_service_port import (
    IAuthMailServicePort,
    SendMailOptions,
)
from app.modules.auth.application.ports.auth_user_repository_port import IAuthUserRepositoryPort
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)

logger = logging.getLogger("ForgotPasswordHandler")

# Shorter-lived than email verification.
PASSWORD_RESET_TTL = timedelta(minutes=15)

FORGOT_PASSWORD_MESSAGE = (
    "If an account with that email exists, a password recovery code has been sent"
)


class ForgotPasswordCommand(Command[dict]):
    def __init__(self, email: str) -> None:
        self.email = email


@command_handler(ForgotPasswordCommand)
class ForgotPasswordHandler(ICommandHandler[ForgotPasswordCommand, dict]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        mail_service: IAuthMailServicePort,
        verification_token_repository: IVerificationTokenRepositoryPort,
    ) -> None:
        self._users = user_repository
        self._mail = mail_service
        self._verification_tokens = verification_token_repository

    async def execute(self, command: ForgotPasswordCommand) -> dict:
        # Deliberately identical response whether or not the email is
        # registered: a distinct "not found" would let an attacker enumerate
        # accounts. Only do the real work when a user actually exists.
        user = await self._users.find_by_email(command.email)
        if user is not None:
            reset_code = generate_verification_code()
            await self._verification_tokens.create(
                user.id,
                VerificationTokenType.PASSWORD_RESET,
                hash_token(reset_code),
                utcnow() + PASSWORD_RESET_TTL,
            )

            # Caught: a mail failure must not fail the token creation, and a
            # 500 for a real user (vs 200 for an unknown one) would reopen the
            # enumeration side channel this handler exists to close.
            try:
                await self._mail.send_email(
                    SendMailOptions(
                        to=user.email,
                        subject="Password recovery request",
                        text=f"Your password recovery code is: {reset_code}",
                        html=f"<b>Your password recovery code is: {reset_code}</b>",
                    )
                )
            except Exception:
                logger.exception("Failed to send password recovery email to %s", user.email)

        return {"message": FORGOT_PASSWORD_MESSAGE}
