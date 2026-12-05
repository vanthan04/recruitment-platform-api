from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RoleRecord:
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class PermissionRecord:
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class IRoleRepository(ABC):
    """Role Repository port — defined in the domain layer, implemented in infrastructure."""

    @abstractmethod
    async def find_all(self) -> list[RoleRecord]: ...

    @abstractmethod
    async def find_by_id(self, id: str) -> RoleRecord | None: ...

    @abstractmethod
    async def find_permission_names_by_role_name(self, role_name: str) -> list[str] | None:
        """``None`` means the role itself doesn't exist (vs. existing with zero permissions)."""

    @abstractmethod
    async def find_permissions_by_role_id(self, role_id: str) -> list[PermissionRecord] | None:
        """``None`` means the role itself doesn't exist."""

    @abstractmethod
    async def role_grants_permission_id(self, role_id: str, permission_id: str) -> bool: ...

    @abstractmethod
    async def count_other_roles_granting_permission_id(
        self, permission_id: str, excluding_role_id: str
    ) -> int: ...

    @abstractmethod
    async def replace_permissions(self, role_id: str, permission_ids: list[str]) -> None:
        """Atomically replaces a role's full permission set."""
