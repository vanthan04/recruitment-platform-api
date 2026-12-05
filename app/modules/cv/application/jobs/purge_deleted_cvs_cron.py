from __future__ import annotations

from app.common.cqrs.bus import CommandBus
from app.modules.cv.application.commands.purge_deleted_cvs_command import (
    PurgeDeletedCvsCommand,
)

# @Cron('0 4 * * *'): daily at 4am, off-peak, alongside the other daily cleanups.
PURGE_DELETED_CVS_TRIGGER = {"hour": 4, "minute": 0}


class PurgeDeletedCvsCron:
    def __init__(self, command_bus: CommandBus) -> None:
        self._command_bus = command_bus

    async def handle(self) -> None:
        await self._command_bus.execute(PurgeDeletedCvsCommand())
