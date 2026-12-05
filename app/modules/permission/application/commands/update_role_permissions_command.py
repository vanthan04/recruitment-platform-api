from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.permission import Permission
from app.modules.permission.application.permissions_service import PermissionsService
from app.modules.permission.domain.exceptions.permission_exceptions import (
    CannotRemoveLastRbacAdminPermissionException,
    PermissionNotFoundException,
    RoleNotFoundException,
)
from app.modules.permission.domain.repositories.permission_repository import (
    IPermissionRepository,
)
from app.modules.permission.domain.repositories.role_repository import (
    IRoleRepository,
    PermissionRecord,
)


class UpdateRolePermissionsCommand(Command[list[PermissionRecord] | None]):
    def __init__(self, role_id: str, permission_ids: list[str]) -> None:
        self.role_id = role_id
        self.permission_ids = permission_ids


@command_handler(UpdateRolePermissionsCommand)
class UpdateRolePermissionsHandler(
    ICommandHandler[UpdateRolePermissionsCommand, list[PermissionRecord] | None]
):
    """Changes what a role can do purely through data — takes effect on the next
    request, because the permission guard re-reads role_permissions (bounded only
    by the short cache, which is invalidated here)."""

    def __init__(
        self,
        role_repository: IRoleRepository,
        permission_repository: IPermissionRepository,
        permissions_service: PermissionsService,
    ) -> None:
        self._roles = role_repository
        self._permissions = permission_repository
        self._permissions_service = permissions_service

    async def execute(self, command: UpdateRolePermissionsCommand) -> list[PermissionRecord] | None:
        role = await self._roles.find_by_id(command.role_id)
        if role is None:
            raise RoleNotFoundException(command.role_id)

        unique_ids = list(dict.fromkeys(command.permission_ids))
        existing = await self._permissions.find_existing_ids(unique_ids)
        if len(existing) != len(unique_ids):
            missing = [i for i in unique_ids if i not in existing]
            raise PermissionNotFoundException(", ".join(missing))

        await self._ensure_rbac_administration_survives(command.role_id, unique_ids)

        await self._roles.replace_permissions(command.role_id, unique_ids)
        self._permissions_service.invalidate_cache()
        return await self._roles.find_permissions_by_role_id(command.role_id)

    async def _ensure_rbac_administration_survives(
        self, role_id: str, new_permission_ids: list[str]
    ) -> None:
        """Self-lockout guard: refuse a write that would leave no role holding
        ``role:permission:manage`` — only a manual DB write could undo it."""
        manage_id = await self._permissions.find_id_by_name(Permission.ROLE_PERMISSION_MANAGE.value)
        if manage_id is None:
            return  # seed data not there yet: nothing to protect
        if manage_id in new_permission_ids:
            return
        if not await self._roles.role_grants_permission_id(role_id, manage_id):
            return
        if await self._roles.count_other_roles_granting_permission_id(manage_id, role_id) == 0:
            raise CannotRemoveLastRbacAdminPermissionException()
