from __future__ import annotations

import logging

from app.common.cqrs.bus import CommandBus
from app.modules.interview.application.commands.send_interview_reminders_command import (
    SendInterviewRemindersCommand,
)

logger = logging.getLogger("SendInterviewRemindersCron")

# @Cron('*/15 * * * *'): a reminder lands within 15 minutes of its target time,
# which is plenty for "about a day before" / "about two hours before", and each
# run is one indexed scan of the next 24h of interviews.
SEND_INTERVIEW_REMINDERS_TRIGGER = {"minute": "*/15"}


class SendInterviewRemindersCron:
    def __init__(self, command_bus: CommandBus) -> None:
        self._command_bus = command_bus

    async def handle(self) -> None:
        # A failing run is logged here, with context, and must not stop the
        # next one from happening.
        try:
            await self._command_bus.execute(SendInterviewRemindersCommand())
        except Exception:
            logger.exception("Interview reminder run failed")
