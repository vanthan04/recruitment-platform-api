from __future__ import annotations

import logging

from app.common.config.settings import Settings
from app.common.events.event_bus import EventBus
from app.modules.application.application.ports.mail_port import (
    ApplicationMailOptions,
    IApplicationMailPort,
)
from app.modules.application.application.ports.user_lookup_port import (
    IApplicationUserLookupPort,
)
from app.modules.application.application.utils.application_mail import (
    build_application_submitted_email,
)
from app.modules.application.infrastructure.events.job_applied_event import (
    JOB_APPLIED_EVENT,
    JobAppliedEvent,
)

logger = logging.getLogger("ApplicationSubmittedMailListener")


class ApplicationSubmittedMailListener:
    """Emails the candidate a confirmation after a successful application.

    Best-effort, like the notification listener: the application is already
    committed and answered, so a mail failure is logged (by id, never by email
    address) and swallowed.
    """

    def __init__(
        self, users: IApplicationUserLookupPort, mail: IApplicationMailPort, settings: Settings
    ) -> None:
        self._users = users
        self._mail = mail
        self._settings = settings

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(JOB_APPLIED_EVENT, self.handle_job_applied)

    async def handle_job_applied(self, event: JobAppliedEvent) -> None:
        try:
            candidate = await self._users.find_contact_by_id(event.user_id)
            if candidate is None:
                return
            email = build_application_submitted_email(
                candidate_name=candidate.full_name,
                job_title=event.job_title,
                applications_url=f"{self._settings.frontend_url.rstrip('/')}/applications",
            )
            await self._mail.send_email(
                ApplicationMailOptions(
                    to=candidate.email, subject=email.subject, html=email.html, text=email.text
                )
            )
        except Exception:
            logger.exception(
                "Failed to email candidate %s about application %s",
                event.user_id,
                event.application_id,
            )
