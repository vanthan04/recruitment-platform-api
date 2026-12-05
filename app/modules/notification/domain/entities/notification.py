from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.notification.domain.exceptions.notification_exceptions import (
    NotificationAlreadyReadException,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType


@dataclass(kw_only=True)
class Notification(BaseEntity):
    """Notification aggregate root. The table has no updatedAt; the inherited field is unused."""

    user_id: str
    type: NotificationType
    title: str
    message: str
    read_at: datetime | None = None
    metadata: dict[str, Any] | None = None

    def mark_as_read(self) -> None:
        if self.read_at is not None:
            raise NotificationAlreadyReadException()
        self.read_at = utcnow()

    @property
    def is_read(self) -> bool:
        return self.read_at is not None
