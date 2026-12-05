from __future__ import annotations

from typing import Annotated

from fastapi import Query, Response

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.dtos.page_options import PageOptionsDto
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.job_alert.application.commands.create_saved_search_command import (
    CreateSavedSearchCommand,
)
from app.modules.job_alert.application.commands.delete_saved_search_command import (
    DeleteSavedSearchCommand,
)
from app.modules.job_alert.application.queries.list_my_saved_searches_query import (
    ListMySavedSearchesQuery,
)
from app.modules.job_alert.presentation.dtos.create_saved_search_dto import CreateSavedSearchDto

saved_search_controller = Controller("/saved-searches", tags=["saved-searches"])
controller = saved_search_controller


@controller.post(
    "",
    permissions=[Permission.SAVED_SEARCH_CREATE],
    summary="Save a search to get emailed when matching jobs are posted (Candidate only)",
)
async def create(
    me: CurrentUser, dto: CreateSavedSearchDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(CreateSavedSearchCommand(me.id, dto.to_input()))
    return ApiResponse.ok(result, "Saved search created successfully")


@controller.get(
    "",
    permissions=[Permission.SAVED_SEARCH_READ],
    summary="List my saved searches (Candidate only)",
)
async def list_saved_searches(
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListMySavedSearchesQuery(me.id, query.page, query.limit))
    return ApiResponse.ok(
        result.saved_searches,
        "Saved searches retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


@controller.delete(
    "/{id}",
    permissions=[Permission.SAVED_SEARCH_DELETE],
    status_code=204,
    summary="Delete a saved search (owner only)",
)
async def delete(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteSavedSearchCommand(me.id, id))
    return Response(status_code=204)
