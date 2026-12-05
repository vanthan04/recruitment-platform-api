from __future__ import annotations

from typing import Any

from app.common.database.models import NotificationModel
from app.modules.notification.domain.entities.notification import Notification
from app.modules.notification.domain.value_objects.notification_type import NotificationType


class NotificationMapper:
    @staticmethod
    def to_domain(raw: NotificationModel) -> Notification:
        return Notification(
            id=raw.id,
            user_id=raw.user_id,
            type=NotificationType(raw.type),
            title=raw.title,
            message=raw.message,
            read_at=raw.read_at,
            metadata=raw.metadata_,
            created_at=raw.created_at,
            updated_at=raw.created_at,
        )

    @staticmethod
    def to_persistence(notification: Notification) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": notification.id,
            "user_id": notification.user_id,
            "type": notification.type.value,
            "title": notification.title,
            "message": notification.message,
            "read_at": notification.read_at,
        }
        # Prisma's `metadata ?? undefined`: no metadata leaves the column alone.
        if notification.metadata is not None:
            data["metadata_"] = notification.metadata
        return data
