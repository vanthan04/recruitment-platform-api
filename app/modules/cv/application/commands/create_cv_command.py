from __future__ import annotations

import logging

from app.common.config.settings import Settings
from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.common.utils.time import utcnow
from app.modules.cv.application.dto.cv_response_dto import CvResponseDto
from app.modules.cv.application.mappers.cv_response_mapper import CvResponseMapper
from app.modules.cv.application.ports.cv_storage_port import CvUploadParams, ICvStoragePort
from app.modules.cv.domain.domain_services.cv_domain_service import (
    CvDomainService,
    UploadedCvFile,
)
from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.domain.value_objects.cv_file_type import CV_FILE_EXTENSIONS
from app.modules.cv.infrastructure.events.cv_uploaded_event import (
    CV_UPLOADED_EVENT,
    CvUploadedEvent,
)

logger = logging.getLogger(__name__)


def build_cv_file_key(user_id: str, cv_id: str, extension: str) -> str:
    """``cvs/{userId}/{year}/{month}/{cvId}.{extension}``: generated here, never
    derived from the client's file name (kept only as ``originalName``)."""
    now = utcnow()
    return f"cvs/{user_id}/{now.year}/{now.month:02d}/{cv_id}.{extension}"


class CreateCvCommand(Command[CvResponseDto]):
    def __init__(self, user_id: str, title: str, file: UploadedCvFile | None) -> None:
        self.user_id = user_id
        self.title = title
        self.file = file


@command_handler(CreateCvCommand)
class CreateCvHandler(ICommandHandler[CreateCvCommand, CvResponseDto]):
    def __init__(
        self,
        cv_repository: ICvRepository,
        cv_storage: ICvStoragePort,
        settings: Settings,
        event_bus: EventBus,
    ) -> None:
        self._cvs = cv_repository
        self._storage = cv_storage
        self._settings = settings
        self._events = event_bus

    async def execute(self, command: CreateCvCommand) -> CvResponseDto:
        file = command.file
        file_type = CvDomainService.validate_uploaded_file(file, self._settings.cv_max_file_size)
        assert file is not None  # validate_uploaded_file refuses a missing file

        cv = Cv(
            title=command.title,
            original_name=file.original_name,
            file_type=file_type,
            mime_type=file.mime_type,
            file_size=file.size,
            file_key="",
            user_id=command.user_id,
        )
        cv.file_key = build_cv_file_key(command.user_id, cv.id, CV_FILE_EXTENSIONS[file_type])

        await self._storage.upload(
            CvUploadParams(key=cv.file_key, content=file.content, mime_type=file.mime_type)
        )

        try:
            saved = await self._cvs.save(cv)
        except Exception:
            # Storage and PostgreSQL are not one transaction: if the insert fails
            # after a successful upload, best-effort remove the orphaned object.
            try:
                await self._storage.delete(cv.file_key)
            except Exception:
                logger.warning("Failed to remove orphaned CV object %s", cv.file_key)
            raise

        # Fire-and-forget: the ai module analyzes the CV asynchronously; the
        # upload response never waits on (or fails because of) that.
        self._events.emit(
            CV_UPLOADED_EVENT, CvUploadedEvent(cv_id=saved.id, user_id=command.user_id)
        )
        return CvResponseMapper.to_dto(saved)
