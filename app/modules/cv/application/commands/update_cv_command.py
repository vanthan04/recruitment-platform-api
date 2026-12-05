from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.domain.unset import UNSET
from app.modules.cv.application.dto.cv_response_dto import CvResponseDto
from app.modules.cv.application.mappers.cv_response_mapper import CvResponseMapper
from app.modules.cv.domain.exceptions.cv_exceptions import CvNotFoundException
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


@dataclass(kw_only=True)
class UpdateCvInput:
    """``UNSET`` leaves the title as it is."""

    title: str | None = UNSET


class UpdateCvCommand(Command[CvResponseDto]):
    def __init__(self, user_id: str, cv_id: str, input: UpdateCvInput) -> None:
        self.user_id = user_id
        self.cv_id = cv_id
        self.input = input


@command_handler(UpdateCvCommand)
class UpdateCvHandler(ICommandHandler[UpdateCvCommand, CvResponseDto]):
    def __init__(self, cv_repository: ICvRepository) -> None:
        self._cvs = cv_repository

    async def execute(self, command: UpdateCvCommand) -> CvResponseDto:
        cv = await self._cvs.find_by_id(command.cv_id)
        if cv is None:
            raise CvNotFoundException(command.cv_id)

        cv.ensure_owner(command.user_id)

        if command.input.title is not UNSET:
            cv.update_title(command.input.title)

        return CvResponseMapper.to_dto(await self._cvs.update(cv))
