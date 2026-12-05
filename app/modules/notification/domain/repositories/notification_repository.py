from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.notification.domain.entities.notification import Notification


@dataclass(frozen=True)
class PaginatedNotifications:
    notifications: list[Notification]
    total: int


class INotificationRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> Notification | None: ...

    @abstractmethod
    async def find_all_by_user_paginated(
        self, user_id: str, page: int, limit: int
    ) -> PaginatedNotifications: ...

    @abstractmethod
    async def save(self, notification: Notification) -> Notification: ...

    @abstractmethod
    async def update(self, notification: Notification) -> Notification: ...

    @abstractmethod
    async def mark_all_as_read(self, user_id: str) -> None: ...
