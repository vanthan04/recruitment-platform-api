from __future__ import annotations

from app.common.cqrs.bus import CommandBus
from app.modules.job.application.commands.close_expired_jobs_command import (
    CloseExpiredJobsCommand,
)

# @Cron(CronExpression.EVERY_HOUR): at minute 0 of every hour.
CLOSE_EXPIRED_JOBS_TRIGGER = {"minute": 0}


class CloseExpiredJobsCron:
    def __init__(self, command_bus: CommandBus) -> None:
        self._command_bus = command_bus

    async def handle(self) -> None:
        await self._command_bus.execute(CloseExpiredJobsCommand())
