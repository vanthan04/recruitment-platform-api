from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class EmailOptions:
    to: str
    subject: str
    text: str | None = None
    html: str | None = None


class IMailService(ABC):
    @abstractmethod
    async def send_email(self, options: EmailOptions) -> None: ...
