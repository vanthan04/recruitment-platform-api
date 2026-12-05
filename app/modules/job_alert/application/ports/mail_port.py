from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class JobAlertMailOptions:
    to: str
    subject: str
    html: str | None = None
    text: str | None = None


class IJobAlertMailPort(ABC):
    @abstractmethod
    async def send_email(self, options: JobAlertMailOptions) -> None: ...
