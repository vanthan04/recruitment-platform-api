from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SendMailOptions:
    to: str
    subject: str
    text: str | None = None
    html: str | None = None


class IAuthMailServicePort(ABC):
    @abstractmethod
    async def send_email(self, options: SendMailOptions) -> None: ...
