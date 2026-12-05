from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.interview.application.dto.interview_response_dto import InterviewResponseDto
from app.modules.interview.application.mappers.interview_response_mapper import (
    InterviewResponseMapper,
)
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
)
from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewApplicationNotFoundException,
    InterviewJobNotFoundException,
    InterviewViewNotAllowedException,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)


class ListInterviewsByApplicationQuery(Query[list[InterviewResponseDto]]):
    def __init__(self, requester_id: str, job_application_id: str) -> None:
        self.requester_id = requester_id
        self.job_application_id = job_application_id


@query_handler(ListInterviewsByApplicationQuery)
class ListInterviewsByApplicationHandler(
    IQueryHandler[ListInterviewsByApplicationQuery, list[InterviewResponseDto]]
):
    def __init__(
        self,
        interview_repository: IInterviewScheduleRepository,
        application_lookup: IInterviewApplicationLookupPort,
        job_lookup: IInterviewJobLookupPort,
    ) -> None:
        self._interviews = interview_repository
        self._applications = application_lookup
        self._jobs = job_lookup

    async def execute(self, query: ListInterviewsByApplicationQuery) -> list[InterviewResponseDto]:
        application = await self._applications.find_by_id(query.job_application_id)
        if application is None:
            raise InterviewApplicationNotFoundException(query.job_application_id)

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            raise InterviewJobNotFoundException(application.job_id)

        is_candidate = application.user_id == query.requester_id
        is_recruiter_owner = job.posted_by_id == query.requester_id
        if not is_candidate and not is_recruiter_owner:
            raise InterviewViewNotAllowedException()

        interviews = await self._interviews.find_by_application_id(query.job_application_id)
        return InterviewResponseMapper.to_dto_list(interviews)
