from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.job_alert.domain.exceptions.job_alert_exceptions import (
    SavedSearchNotFoundException,
    SavedSearchOwnershipException,
)
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
)


class DeleteSavedSearchCommand(Command[None]):
    def __init__(self, user_id: str, saved_search_id: str) -> None:
        self.user_id = user_id
        self.saved_search_id = saved_search_id


@command_handler(DeleteSavedSearchCommand)
class DeleteSavedSearchHandler(ICommandHandler[DeleteSavedSearchCommand, None]):
    def __init__(self, saved_search_repository: ISavedSearchRepository) -> None:
        self._saved_searches = saved_search_repository

    async def execute(self, command: DeleteSavedSearchCommand) -> None:
        saved_search = await self._saved_searches.find_by_id(command.saved_search_id)
        if saved_search is None:
            raise SavedSearchNotFoundException(command.saved_search_id)
        if saved_search.user_id != command.user_id:
            raise SavedSearchOwnershipException()
        await self._saved_searches.delete(command.saved_search_id)
