from __future__ import annotations

from datetime import datetime
from typing import Any

from app.common.dtos.base_dto import ResponseModel
from app.modules.notification.domain.value_objects.notification_type import NotificationType


class NotificationResponseDto(ResponseModel):
    id: str
    type: NotificationType
    title: str
    message: str
    read_at: datetime | None
    metadata: dict[str, Any] | None
    created_at: datetime
