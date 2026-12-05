from __future__ import annotations

from app.common.cqrs.bus import CommandBus
from app.modules.auth.application.commands.cleanup_expired_tokens_command import (
    CleanupExpiredTokensCommand,
)

# Daily at 3am: off-peak, no need for hourly like job-closing. (@Cron("0 3 * * *"))
CLEANUP_EXPIRED_TOKENS_TRIGGER = {"hour": 3, "minute": 0}


class CleanupExpiredTokensCron:
    def __init__(self, command_bus: CommandBus) -> None:
        self._command_bus = command_bus

    async def handle(self) -> None:
        await self._command_bus.execute(CleanupExpiredTokensCommand())
