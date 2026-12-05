from __future__ import annotations

from email.message import EmailMessage

import aiosmtplib

from app.common.config.settings import Settings
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService

# Without these a slow/unreachable SMTP host hangs on the OS TCP timeout —
# and mail is sent inline in request handlers, so that hang would be theirs.
SMTP_TIMEOUT_SECONDS = 15


class SmtpMailProvider(IMailService):
    """SMTP via aiosmtplib (nodemailer in NestJS): ``secure: false`` there = plain
    connection upgraded with STARTTLS when the server offers it, same here."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send_email(self, options: EmailOptions) -> None:
        s = self._settings
        message = EmailMessage()
        message["From"] = s.mail_from
        message["To"] = options.to
        message["Subject"] = options.subject
        message.set_content(options.text or "")
        if options.html:
            message.add_alternative(options.html, subtype="html")
        await aiosmtplib.send(
            message,
            hostname=s.mail_host,
            port=s.mail_port,
            username=s.mail_user,
            password=s.mail_pass,
            use_tls=s.mail_port == 465,
            start_tls=None if s.mail_port != 465 else False,
            timeout=SMTP_TIMEOUT_SECONDS,
        )
