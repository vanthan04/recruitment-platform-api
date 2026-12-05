from __future__ import annotations

from abc import ABC, abstractmethod

from app.modules.permission.domain.repositories.role_repository import PermissionRecord


class IPermissionRepository(ABC):
    @abstractmethod
    async def find_all(self) -> list[PermissionRecord]: ...

    @abstractmethod
    async def find_existing_ids(self, ids: list[str]) -> set[str]:
        """The subset of ``ids`` that actually exist."""

    @abstractmethod
    async def find_id_by_name(self, name: str) -> str | None: ...
