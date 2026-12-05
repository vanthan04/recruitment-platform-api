from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class InterviewMailOptions:
    to: str
    subject: str
    html: str | None = None
    text: str | None = None


class IInterviewMailPort(ABC):
    @abstractmethod
    async def send_email(self, options: InterviewMailOptions) -> None: ...
