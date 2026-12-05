from __future__ import annotations

from fastapi import Request, Response

from app.common.config.settings import Settings
from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.cv.application.commands.create_cv_command import CreateCvCommand
from app.modules.cv.application.commands.delete_cv_command import DeleteCvCommand
from app.modules.cv.application.commands.publish_cv_command import PublishCvCommand
from app.modules.cv.application.commands.update_cv_command import UpdateCvCommand
from app.modules.cv.application.queries.download_cv_query import DownloadCvQuery
from app.modules.cv.application.queries.get_cv_query import GetCvQuery
from app.modules.cv.application.queries.list_my_cvs_query import ListMyCvsQuery
from app.modules.cv.presentation.cv_upload import read_create_cv_request
from app.modules.cv.presentation.dtos.cv_dtos import UpdateCvDto

cv_controller = Controller("/cvs", tags=["cvs"])
controller = cv_controller


@controller.post(
    "",
    permissions=[Permission.CV_CREATE],
    summary="Upload a new CV (PDF/DOC/DOCX), multipart fields: file, title",
)
async def create(
    request: Request,
    me: CurrentUser,
    settings: Settings = Inject(Settings),
    command_bus: CommandBus = Inject(CommandBus),
):
    dto, file = await read_create_cv_request(request, settings.cv_max_file_size)
    result = await command_bus.execute(CreateCvCommand(me.id, dto.title, file))
    return ApiResponse.ok(result, "CV uploaded successfully")


@controller.get("", permissions=[Permission.CV_READ_OWN], summary="List all my CVs")
async def list_my_cvs(me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(ListMyCvsQuery(me.id))
    return ApiResponse.ok(result, "CVs retrieved successfully")


@controller.get(
    "/{id}",
    summary="Get CV metadata by ID (owner or a recruiter whose job it was applied to)",
)
async def get_by_id(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetCvQuery(me.id, id))
    return ApiResponse.ok(result, "CV retrieved successfully")


@controller.get(
    "/{id}/download",
    summary="Get a time-limited presigned download URL for the CV file "
    "(owner or a recruiter whose job the CV was applied to)",
)
async def download(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(DownloadCvQuery(me.id, id))
    return ApiResponse.ok(result, "Download URL generated successfully")


@controller.patch("/{id}", permissions=[Permission.CV_UPDATE_OWN], summary="Update CV title")
async def update(
    id: str, me: CurrentUser, dto: UpdateCvDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(UpdateCvCommand(me.id, id, dto.to_input()))
    return ApiResponse.ok(result, "CV updated successfully")


@controller.patch("/{id}/publish", permissions=[Permission.CV_UPDATE_OWN], summary="Publish CV")
async def publish(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(PublishCvCommand(me.id, id))
    return ApiResponse.ok(result, "CV published successfully")


@controller.delete(
    "/{id}",
    permissions=[Permission.CV_DELETE_OWN],
    status_code=204,
    summary="Delete CV (soft delete)",
)
async def delete(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteCvCommand(me.id, id))
    return Response(status_code=204)
