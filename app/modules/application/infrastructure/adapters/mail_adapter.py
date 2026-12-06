from __future__ import annotations

from app.modules.application.application.ports.mail_port import (
    ApplicationMailOptions,
    IApplicationMailPort,
)
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService


class ApplicationMailAdapter(IApplicationMailPort):
    def __init__(self, mail_service: IMailService) -> None:
        self._mail = mail_service

    async def send_email(self, options: ApplicationMailOptions) -> None:
        await self._mail.send_email(
            EmailOptions(
                to=options.to, subject=options.subject, html=options.html, text=options.text
            )
        )
