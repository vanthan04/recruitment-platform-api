from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.cv.domain.exceptions.cv_exceptions import (
    CvNotFoundException,
    CvReferencedByActiveApplicationException,
)
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


class DeleteCvCommand(Command[None]):
    def __init__(self, user_id: str, cv_id: str) -> None:
        self.user_id = user_id
        self.cv_id = cv_id


@command_handler(DeleteCvCommand)
class DeleteCvHandler(ICommandHandler[DeleteCvCommand, None]):
    """Soft delete only: the stored file stays until the retention purge."""

    def __init__(self, cv_repository: ICvRepository) -> None:
        self._cvs = cv_repository

    async def execute(self, command: DeleteCvCommand) -> None:
        cv = await self._cvs.find_by_id(command.cv_id)
        if cv is None:
            raise CvNotFoundException(command.cv_id)

        cv.ensure_owner(command.user_id)

        if await self._cvs.has_active_application_reference(command.cv_id):
            raise CvReferencedByActiveApplicationException()

        cv.soft_delete()
        await self._cvs.update(cv)
