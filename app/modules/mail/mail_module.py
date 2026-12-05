from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.mail.domain.ports.mail_service_port import IMailService
from app.modules.mail.infrastructure.providers.smtp_mail_provider import SmtpMailProvider


def _providers(container: Container) -> None:
    container.bind(IMailService, SmtpMailProvider)


mail_module = Module(name="mail", providers=_providers)
