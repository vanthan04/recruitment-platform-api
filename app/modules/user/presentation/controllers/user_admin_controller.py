from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.user.application.commands.admin_update_user_status_command import (
    AdminUpdateUserInput,
    AdminUpdateUserStatusCommand,
)
from app.modules.user.application.queries.admin_list_users_query import AdminListUsersQuery
from app.modules.user.presentation.dtos.user_dtos import AdminListUsersDto, AdminUpdateUserStatusDto

user_admin_controller = Controller("/admin/users", tags=["admin/users"])
controller = user_admin_controller


@controller.get("", permissions=[Permission.USER_READ], summary="List users (Admin)")
async def list_users(
    query: Annotated[AdminListUsersDto, Query()], query_bus: QueryBus = Inject(QueryBus)
):
    result = await query_bus.execute(AdminListUsersQuery(query.page, query.limit))
    return ApiResponse.ok(
        result.users,
        "User list retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


@controller.patch(
    "/{id}", permissions=[Permission.USER_UPDATE], summary="Update a user's status or role (Admin)"
)
async def update_status(
    id: str,
    me: CurrentUser,
    dto: AdminUpdateUserStatusDto,
    command_bus: CommandBus = Inject(CommandBus),
):
    result = await command_bus.execute(
        AdminUpdateUserStatusCommand(
            me.id, id, AdminUpdateUserInput(status=dto.status, role=dto.role)
        )
    )
    return ApiResponse.ok(None, result.message)
