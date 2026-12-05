from __future__ import annotations

import time
from dataclasses import dataclass

from app.modules.permission.domain.repositories.role_repository import IRoleRepository

CACHE_TTL_SECONDS = 30.0


@dataclass
class _CacheEntry:
    expires_at: float
    permissions: frozenset[str]


class PermissionsService:
    """Role -> permission names, read from the DB with a tiny in-process TTL cache.

    Any RBAC admin write calls ``invalidate_cache()`` so a permission change
    takes effect immediately instead of waiting out the TTL.
    """

    def __init__(self, role_repository: IRoleRepository) -> None:
        self._role_repository = role_repository
        self._cache: dict[str, _CacheEntry] = {}

    async def get_permissions_for_role(self, role_name: str) -> frozenset[str]:
        cached = self._cache.get(role_name)
        if cached and cached.expires_at > time.monotonic():
            return cached.permissions
        names = await self._role_repository.find_permission_names_by_role_name(role_name)
        permissions = frozenset(names or [])
        self._cache[role_name] = _CacheEntry(time.monotonic() + CACHE_TTL_SECONDS, permissions)
        return permissions

    def invalidate_cache(self) -> None:
        self._cache.clear()
