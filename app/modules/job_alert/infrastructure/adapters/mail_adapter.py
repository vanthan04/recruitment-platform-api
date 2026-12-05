from __future__ import annotations

from app.modules.job_alert.application.ports.mail_port import (
    IJobAlertMailPort,
    JobAlertMailOptions,
)
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService


class JobAlertMailAdapter(IJobAlertMailPort):
    def __init__(self, mail_service: IMailService) -> None:
        self._mail = mail_service

    async def send_email(self, options: JobAlertMailOptions) -> None:
        await self._mail.send_email(
            EmailOptions(
                to=options.to, subject=options.subject, html=options.html, text=options.text
            )
        )
