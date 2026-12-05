from __future__ import annotations

from enum import StrEnum


class NotificationType(StrEnum):
    NEW_APPLICATION = "NEW_APPLICATION"
    APPLICATION_STATUS_CHANGED = "APPLICATION_STATUS_CHANGED"
    NEW_MESSAGE = "NEW_MESSAGE"
