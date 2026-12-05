from __future__ import annotations

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import Inject
from app.modules.permission.application.commands.update_role_permissions_command import (
    UpdateRolePermissionsCommand,
)
from app.modules.permission.application.queries.get_role_permissions_query import (
    GetRolePermissionsQuery,
)
from app.modules.permission.application.queries.get_role_query import GetRoleQuery
from app.modules.permission.application.queries.list_permissions_query import (
    ListPermissionsQuery,
)
from app.modules.permission.application.queries.list_roles_query import ListRolesQuery
from app.modules.permission.presentation.dtos.rbac_response_dto import (
    PermissionResponseDto,
    RoleResponseDto,
)
from app.modules.permission.presentation.dtos.update_role_permissions_dto import (
    UpdateRolePermissionsDto,
)

rbac_admin_controller = Controller(
    "/admin", tags=["admin/rbac"], permissions=[Permission.ROLE_PERMISSION_MANAGE]
)
controller = rbac_admin_controller


@controller.get("/roles", summary="List all roles (Admin)")
async def list_roles(query_bus: QueryBus = Inject(QueryBus)):
    roles = await query_bus.execute(ListRolesQuery())
    return ApiResponse.ok([RoleResponseDto.of(r) for r in roles], "Roles retrieved successfully")


@controller.get("/roles/{id}", summary="Get a role by id (Admin)")
async def get_role(id: str, query_bus: QueryBus = Inject(QueryBus)):
    role = await query_bus.execute(GetRoleQuery(id))
    return ApiResponse.ok(RoleResponseDto.of(role), "Role retrieved successfully")


@controller.get("/permissions", summary="List all permissions (Admin)")
async def list_permissions(query_bus: QueryBus = Inject(QueryBus)):
    permissions = await query_bus.execute(ListPermissionsQuery())
    return ApiResponse.ok(
        [PermissionResponseDto.of(p) for p in permissions], "Permissions retrieved successfully"
    )


@controller.get("/roles/{id}/permissions", summary="List a role's assigned permissions (Admin)")
async def get_role_permissions(id: str, query_bus: QueryBus = Inject(QueryBus)):
    permissions = await query_bus.execute(GetRolePermissionsQuery(id))
    return ApiResponse.ok(
        [PermissionResponseDto.of(p) for p in permissions],
        "Role permissions retrieved successfully",
    )


@controller.put(
    "/roles/{id}/permissions", summary="Replace a role's permission assignments (Admin)"
)
async def update_role_permissions(
    id: str, dto: UpdateRolePermissionsDto, command_bus: CommandBus = Inject(CommandBus)
):
    permissions = await command_bus.execute(UpdateRolePermissionsCommand(id, dto.permission_ids))
    data = [PermissionResponseDto.of(p) for p in permissions] if permissions is not None else None
    return ApiResponse.ok(data, "Role permissions updated successfully")
