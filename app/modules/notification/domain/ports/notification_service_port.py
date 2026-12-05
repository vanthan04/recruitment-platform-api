from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.modules.notification.domain.value_objects.notification_type import NotificationType


@dataclass(frozen=True, kw_only=True)
class NotifyInput:
    user_id: str
    type: NotificationType
    title: str
    message: str
    metadata: dict[str, Any] | None = None


class INotificationService(ABC):
    """What other modules depend on to create a notification — mirrors IMailService:
    a stable interface bound in this module's providers, so callers (e.g. chat)
    never need to know it is backed by CreateNotificationCommand underneath."""

    @abstractmethod
    async def notify(self, input: NotifyInput) -> None: ...
