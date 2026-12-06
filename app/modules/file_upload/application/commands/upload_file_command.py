from __future__ import annotations

import posixpath
from collections.abc import Sequence

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.dtos.base_dto import ResponseModel
from app.modules.file_upload.domain.domain_services.file_upload_domain_service import (
    FileUploadDomainService,
)
from app.modules.file_upload.domain.exceptions.file_upload_exceptions import (
    FileMissingException,
    InvalidFileTypeException,
)
from app.modules.file_upload.domain.providers.file_storage_provider import (
    IFileStorageProvider,
    UploadBufferParams,
    UploadedFile,
)
from app.modules.file_upload.domain.value_objects.upload_folder import (
    ALLOWED_MIME_TYPES_BY_FOLDER,
    UploadFolder,
    build_private_upload_key,
    is_private_upload_folder,
)

DEFAULT_ALLOWED_MIME_TYPES = ALLOWED_MIME_TYPES_BY_FOLDER[UploadFolder.AVATARS]


class UploadFileResult(ResponseModel):
    """Exactly one field is set (the other is left out of the JSON)."""

    url: str | None = None
    """Public folders (avatars, company-logos): usable directly."""
    key: str | None = None
    """Private folders (chat-attachments), instead of ``url``: an opaque storage
    key, never a fetchable link. The caller stores it and exchanges it for a
    short-lived signed URL at read time (chat's attachment URL resolver)."""


class UploadFileCommand(Command[UploadFileResult]):
    def __init__(
        self,
        file: UploadedFile | None,
        folder: str | None = None,
        allowed_mime_types: Sequence[str] = DEFAULT_ALLOWED_MIME_TYPES,
    ) -> None:
        self.file = file
        self.folder = folder
        self.allowed_mime_types = allowed_mime_types


@command_handler(UploadFileCommand)
class UploadFileHandler(ICommandHandler[UploadFileCommand, UploadFileResult]):
    def __init__(self, storage_provider: IFileStorageProvider) -> None:
        self._storage = storage_provider

    async def execute(self, command: UploadFileCommand) -> UploadFileResult:
        file, folder = command.file, command.folder
        if file is None:
            raise FileMissingException()
        if file.mime_type not in command.allowed_mime_types:
            raise InvalidFileTypeException(file.mime_type)
        FileUploadDomainService.validate_file_signature(file)

        if folder and is_private_upload_folder(folder):
            key = build_private_upload_key(
                UploadFolder(folder), posixpath.splitext(file.original_name)[1]
            )
            await self._storage.upload_buffer(
                UploadBufferParams(key=key, content=file.content, mime_type=file.mime_type)
            )
            return UploadFileResult(key=key)

        return UploadFileResult(url=await self._storage.upload(file, folder))
