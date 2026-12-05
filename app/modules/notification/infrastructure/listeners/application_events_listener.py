from __future__ import annotations

import logging

from app.common.constants.application_status_label import application_status_label_vi
from app.common.cqrs.bus import CommandBus
from app.common.events.event_bus import EventBus
from app.modules.application.infrastructure.events.application_status_changed_event import (
    APPLICATION_STATUS_CHANGED_EVENT,
    ApplicationStatusChangedEvent,
)
from app.modules.application.infrastructure.events.job_applied_event import (
    JOB_APPLIED_EVENT,
    JobAppliedEvent,
)
from app.modules.notification.application.commands.create_notification_command import (
    CreateNotificationCommand,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType

logger = logging.getLogger("ApplicationEventsListener")


class ApplicationEventsListener:
    """Turns application events into notifications.

    Notification creation is best-effort: the application itself already
    committed and answered before the event fired, so a failure here is logged
    and swallowed, never raised into the emitter.
    """

    def __init__(self, command_bus: CommandBus) -> None:
        self._commands = command_bus

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(JOB_APPLIED_EVENT, self.handle_job_applied)
        event_bus.on(APPLICATION_STATUS_CHANGED_EVENT, self.handle_application_status_changed)

    async def handle_job_applied(self, event: JobAppliedEvent) -> None:
        try:
            await self._commands.execute(
                CreateNotificationCommand(
                    event.recruiter_id,
                    NotificationType.NEW_APPLICATION,
                    "Có đơn ứng tuyển mới",
                    f'Bạn có đơn ứng tuyển mới cho vị trí "{event.job_title}"',
                    {"applicationId": event.application_id, "jobId": event.job_id},
                )
            )
        except Exception:
            logger.exception(
                "Failed to create notification for %s (application %s)",
                JOB_APPLIED_EVENT,
                event.application_id,
            )

    async def handle_application_status_changed(self, event: ApplicationStatusChangedEvent) -> None:
        # The label, not the raw enum name ("is now HIRED") — same wording as
        # the status badge and the status line posted in the chat.
        label = application_status_label_vi(event.status)
        try:
            await self._commands.execute(
                CreateNotificationCommand(
                    event.candidate_id,
                    NotificationType.APPLICATION_STATUS_CHANGED,
                    "Đơn ứng tuyển được cập nhật",
                    f'Đơn ứng tuyển của bạn cho vị trí "{event.job_title}" '
                    f'đã chuyển sang trạng thái "{label}"',
                    {
                        "applicationId": event.application_id,
                        "jobId": event.job_id,
                        "status": event.status,
                    },
                )
            )
        except Exception:
            logger.exception(
                "Failed to create notification for %s (application %s)",
                APPLICATION_STATUS_CHANGED_EVENT,
                event.application_id,
            )
