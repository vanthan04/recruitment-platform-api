from __future__ import annotations

from fastapi import Request

from app.common.config.settings import Settings
from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus
from app.common.dtos.api_response import ApiResponse
from app.common.guards.guards import Inject
from app.modules.file_upload.application.commands.upload_file_command import UploadFileCommand
from app.modules.file_upload.domain.value_objects.upload_folder import (
    ALLOWED_MIME_TYPES_BY_FOLDER,
)
from app.modules.file_upload.presentation.file_upload_request import read_upload_file_request

file_upload_controller = Controller("/files", tags=["files"])
controller = file_upload_controller


@controller.post(
    "/upload",
    # Any signed-in user (the JWT guard only, no permission), as in the NestJS API.
    summary="Upload file (Ảnh, tài liệu...), multipart fields: file, folder",
)
async def upload_file(
    request: Request,
    settings: Settings = Inject(Settings),
    command_bus: CommandBus = Inject(CommandBus),
):
    dto, file = await read_upload_file_request(request, settings.generic_upload_max_file_size)
    result = await command_bus.execute(
        UploadFileCommand(file, dto.folder.value, ALLOWED_MIME_TYPES_BY_FOLDER[dto.folder])
    )
    return ApiResponse.ok(result, "Upload file thành công")
