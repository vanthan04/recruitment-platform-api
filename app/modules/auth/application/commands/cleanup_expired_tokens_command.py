from __future__ import annotations

import asyncio
import logging

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.time import utcnow
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)

logger = logging.getLogger("CleanupExpiredTokensHandler")


class CleanupExpiredTokensCommand(Command[None]):
    """Dispatched by the daily cron (``jobs/cleanup_expired_tokens_cron.py``). Purges
    rows that can never be used again so these tables don't grow unbounded."""


@command_handler(CleanupExpiredTokensCommand)
class CleanupExpiredTokensHandler(ICommandHandler[CleanupExpiredTokensCommand, None]):
    def __init__(
        self,
        refresh_token_repository: IRefreshTokenRepositoryPort,
        verification_token_repository: IVerificationTokenRepositoryPort,
    ) -> None:
        self._refresh_tokens = refresh_token_repository
        self._verification_tokens = verification_token_repository

    async def execute(self, command: CleanupExpiredTokensCommand) -> None:
        now = utcnow()
        refresh_deleted, verification_deleted = await asyncio.gather(
            self._refresh_tokens.delete_expired(now),
            self._verification_tokens.delete_expired_or_used(now),
        )
        if refresh_deleted > 0 or verification_deleted > 0:
            logger.info(
                "Cleaned up %d expired refresh token(s) and %d expired/used verification token(s)",
                refresh_deleted,
                verification_deleted,
            )
