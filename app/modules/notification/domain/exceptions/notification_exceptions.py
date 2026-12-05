from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
)


class NotificationNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Notification", id, "NOTIFICATION_NOT_FOUND")


class NotificationAlreadyReadException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Notification is already read", "NOTIFICATION_ALREADY_READ")
