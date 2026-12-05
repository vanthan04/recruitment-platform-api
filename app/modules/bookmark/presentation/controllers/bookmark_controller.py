from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.dtos.page_options import PageOptionsDto
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.bookmark.application.commands.toggle_bookmark_command import (
    ToggleBookmarkCommand,
)
from app.modules.bookmark.application.queries.list_bookmarks_query import ListBookmarksQuery

bookmark_controller = Controller("/bookmarks", tags=["bookmarks"])
controller = bookmark_controller


@controller.post(
    "/toggle/{job_id}",
    permissions=[Permission.BOOKMARK_MANAGE],
    summary="Toggle bookmark for a job (Candidate only)",
)
async def toggle(job_id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(ToggleBookmarkCommand(me.id, job_id))
    return ApiResponse.ok(result, "Job bookmarked" if result.bookmarked else "Bookmark removed")


@controller.get(
    "", permissions=[Permission.BOOKMARK_READ], summary="List my bookmarked jobs (Candidate only)"
)
async def list_bookmarks(
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListBookmarksQuery(me.id, query.page, query.limit))
    return ApiResponse.ok(
        result.bookmarks,
        "Bookmarks retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )
