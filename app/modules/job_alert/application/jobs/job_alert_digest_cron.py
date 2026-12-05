from __future__ import annotations

from app.common.cqrs.bus import CommandBus
from app.modules.job_alert.application.commands.send_job_alert_digests_command import (
    SendJobAlertDigestsCommand,
)

# @Cron('0 7 * * *'): every day at 07:00 server time.
JOB_ALERT_DIGEST_TRIGGER = {"hour": 7, "minute": 0}


class JobAlertDigestCron:
    def __init__(self, command_bus: CommandBus) -> None:
        self._command_bus = command_bus

    async def handle(self) -> None:
        await self._command_bus.execute(SendJobAlertDigestsCommand())
