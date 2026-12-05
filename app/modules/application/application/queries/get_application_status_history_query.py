from __future__ import annotations

from datetime import datetime

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.dtos.base_dto import ResponseModel
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.domain.exceptions.application_exceptions import (
    ApplicationHistoryViewNotAllowedException,
    JobApplicationNotFoundException,
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    IApplicationStatusHistoryRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


class ApplicationStatusHistoryItemDto(ResponseModel):
    id: str
    from_status: str | None
    to_status: str
    note: str | None
    changed_by_id: str | None
    created_at: datetime


class GetApplicationStatusHistoryQuery(Query[list[ApplicationStatusHistoryItemDto]]):
    def __init__(self, requester_id: str, application_id: str) -> None:
        self.requester_id = requester_id
        self.application_id = application_id


@query_handler(GetApplicationStatusHistoryQuery)
class GetApplicationStatusHistoryHandler(
    IQueryHandler[GetApplicationStatusHistoryQuery, list[ApplicationStatusHistoryItemDto]]
):
    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        history_repository: IApplicationStatusHistoryRepository,
        job_lookup: IJobLookupPort,
    ) -> None:
        self._applications = application_repository
        self._history = history_repository
        self._jobs = job_lookup

    async def execute(
        self, query: GetApplicationStatusHistoryQuery
    ) -> list[ApplicationStatusHistoryItemDto]:
        application = await self._applications.find_by_id(query.application_id)
        if application is None:
            raise JobApplicationNotFoundException(query.application_id)

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            raise ReferencedJobNotFoundException(application.job_id)

        # Either side of the application: the candidate who applied or the
        # recruiter who posted the job.
        is_candidate = application.user_id == query.requester_id
        is_recruiter_owner = job.posted_by_id == query.requester_id
        if not is_candidate and not is_recruiter_owner:
            raise ApplicationHistoryViewNotAllowedException()

        entries = await self._history.find_by_application_id(query.application_id)
        return [
            ApplicationStatusHistoryItemDto(
                id=entry.id,
                from_status=entry.from_status.value if entry.from_status else None,
                to_status=entry.to_status.value,
                note=entry.note,
                changed_by_id=entry.changed_by_id,
                created_at=entry.created_at,
            )
            for entry in entries
        ]
