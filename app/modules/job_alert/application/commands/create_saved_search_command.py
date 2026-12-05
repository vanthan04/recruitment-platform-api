from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.work_mode import WorkMode
from app.modules.job_alert.application.dto.saved_search_response_dto import (
    SavedSearchResponseDto,
)
from app.modules.job_alert.application.mappers.saved_search_response_mapper import (
    SavedSearchResponseMapper,
)
from app.modules.job_alert.application.ports.category_lookup_port import (
    IJobAlertCategoryLookupPort,
)
from app.modules.job_alert.domain.entities.saved_search import SavedSearch
from app.modules.job_alert.domain.exceptions.job_alert_exceptions import (
    SavedSearchCategoryNotFoundException,
    TooManySavedSearchesException,
)
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
)

# Each saved search costs the daily digest cron a job query + an email send:
# nothing else stops one account from creating an unbounded number of them.
MAX_SAVED_SEARCHES_PER_USER = 20


@dataclass(frozen=True, kw_only=True)
class CreateSavedSearchInput:
    keyword: str | None = None
    location: str | None = None
    category_id: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None


class CreateSavedSearchCommand(Command[SavedSearchResponseDto]):
    def __init__(self, user_id: str, input: CreateSavedSearchInput) -> None:
        self.user_id = user_id
        self.input = input


@command_handler(CreateSavedSearchCommand)
class CreateSavedSearchHandler(ICommandHandler[CreateSavedSearchCommand, SavedSearchResponseDto]):
    def __init__(
        self,
        saved_search_repository: ISavedSearchRepository,
        category_lookup: IJobAlertCategoryLookupPort,
    ) -> None:
        self._saved_searches = saved_search_repository
        self._categories = category_lookup

    async def execute(self, command: CreateSavedSearchCommand) -> SavedSearchResponseDto:
        data = command.input
        if await self._saved_searches.count_by_user_id(command.user_id) >= (
            MAX_SAVED_SEARCHES_PER_USER
        ):
            raise TooManySavedSearchesException(MAX_SAVED_SEARCHES_PER_USER)

        if data.category_id and not await self._categories.exists(data.category_id):
            raise SavedSearchCategoryNotFoundException(data.category_id)

        saved = await self._saved_searches.save(
            SavedSearch(
                user_id=command.user_id,
                keyword=data.keyword,
                location=data.location,
                category_id=data.category_id,
                employment_type=EmploymentType(data.employment_type)
                if data.employment_type
                else None,
                work_mode=WorkMode(data.work_mode) if data.work_mode else None,
            )
        )
        return SavedSearchResponseMapper.to_dto(saved)
