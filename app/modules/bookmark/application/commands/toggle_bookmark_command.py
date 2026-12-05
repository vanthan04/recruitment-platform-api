from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.bookmark.application.dto.bookmark_response_dto import ToggleBookmarkResultDto
from app.modules.bookmark.application.ports.job_lookup_port import IJobLookupPort
from app.modules.bookmark.domain.entities.bookmark import Bookmark
from app.modules.bookmark.domain.exceptions.bookmark_exceptions import (
    BookmarkedJobNotFoundException,
)
from app.modules.bookmark.domain.repositories.bookmark_repository import IBookmarkRepository


class ToggleBookmarkCommand(Command[ToggleBookmarkResultDto]):
    def __init__(self, user_id: str, job_id: str) -> None:
        self.user_id = user_id
        self.job_id = job_id


@command_handler(ToggleBookmarkCommand)
class ToggleBookmarkHandler(ICommandHandler[ToggleBookmarkCommand, ToggleBookmarkResultDto]):
    def __init__(
        self, bookmark_repository: IBookmarkRepository, job_lookup: IJobLookupPort
    ) -> None:
        self._bookmarks = bookmark_repository
        self._jobs = job_lookup

    async def execute(self, command: ToggleBookmarkCommand) -> ToggleBookmarkResultDto:
        if not await self._jobs.exists(command.job_id):
            raise BookmarkedJobNotFoundException(command.job_id)

        existing = await self._bookmarks.find_by_user_id_and_job_id(command.user_id, command.job_id)
        if existing is not None:
            await self._bookmarks.delete(command.user_id, command.job_id)
            return ToggleBookmarkResultDto(bookmarked=False)

        # A concurrent double-toggle that loses the race on the unique
        # (userId, jobId) index surfaces as 409 DUPLICATE_ENTITY, as in Nest.
        await self._bookmarks.save(Bookmark(user_id=command.user_id, job_id=command.job_id))
        return ToggleBookmarkResultDto(bookmarked=True)
