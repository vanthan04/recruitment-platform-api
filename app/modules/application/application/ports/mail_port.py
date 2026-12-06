from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ApplicationMailOptions:
    to: str
    subject: str
    html: str | None = None
    text: str | None = None


class IApplicationMailPort(ABC):
    """What the application module needs from the mail module."""

    @abstractmethod
    async def send_email(self, options: ApplicationMailOptions) -> None: ...
