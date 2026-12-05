from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.dtos.page_options import PageOptionsDto
from app.common.guards.guards import CurrentUser, Inject
from app.modules.notification.application.commands.mark_all_as_read_command import (
    MarkAllAsReadCommand,
)
from app.modules.notification.application.commands.mark_as_read_command import MarkAsReadCommand
from app.modules.notification.application.queries.list_my_notifications_query import (
    ListMyNotificationsQuery,
)

# JwtAuthGuard only (no PermissionGuard): every signed-in user has notifications.
notification_controller = Controller("/notifications", tags=["notifications"])
controller = notification_controller


@controller.get("", summary="List my notifications")
async def list_notifications(
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListMyNotificationsQuery(me.id, query.page, query.limit))
    return ApiResponse.ok(
        result.notifications,
        "Notifications retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


@controller.patch("/{id}/read", summary="Mark one notification as read")
async def mark_as_read(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(MarkAsReadCommand(me.id, id))
    return ApiResponse.ok(result, "Notification marked as read")


@controller.patch("/read-all", summary="Mark all my notifications as read")
async def mark_all_as_read(me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(MarkAllAsReadCommand(me.id))
    return ApiResponse.ok(None, "All notifications marked as read")
