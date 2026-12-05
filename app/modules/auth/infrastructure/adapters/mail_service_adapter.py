from __future__ import annotations

from app.modules.auth.application.ports.auth_mail_service_port import (
    IAuthMailServicePort,
    SendMailOptions,
)
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService


class AuthMailAdapter(IAuthMailServicePort):
    def __init__(self, mail_service: IMailService) -> None:
        self._mail = mail_service

    async def send_email(self, options: SendMailOptions) -> None:
        await self._mail.send_email(
            EmailOptions(
                to=options.to, subject=options.subject, html=options.html, text=options.text
            )
        )
