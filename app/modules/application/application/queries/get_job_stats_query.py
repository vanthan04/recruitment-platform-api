from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.ownership import ensure_owner
from app.modules.application.application.dto.job_stats_response_dto import JobStatsResponseDto
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.domain.exceptions.application_exceptions import (
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus


class GetJobStatsQuery(Query[JobStatsResponseDto]):
    def __init__(self, recruiter_id: str, job_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.job_id = job_id


@query_handler(GetJobStatsQuery)
class GetJobStatsHandler(IQueryHandler[GetJobStatsQuery, JobStatsResponseDto]):
    def __init__(
        self, application_repository: IJobApplicationRepository, job_lookup: IJobLookupPort
    ) -> None:
        self._applications = application_repository
        self._jobs = job_lookup

    async def execute(self, query: GetJobStatsQuery) -> JobStatsResponseDto:
        job = await self._jobs.find_by_id(query.job_id)
        if job is None:
            raise ReferencedJobNotFoundException(query.job_id)

        ensure_owner(
            job.posted_by_id,
            query.recruiter_id,
            "Only the job poster can view job stats",
            "APPLICATION_STATS_ACCESS_DENIED",
        )

        counts = await self._applications.count_by_job_id_grouped_by_status(query.job_id)
        by_status = {status: counts.get(status.value, 0) for status in ApplicationStatus}

        return JobStatsResponseDto(
            job_id=query.job_id,
            view_count=job.view_count,
            total_applications=sum(by_status.values()),
            applied=by_status[ApplicationStatus.APPLIED],
            screening=by_status[ApplicationStatus.SCREENING],
            shortlisted=by_status[ApplicationStatus.SHORTLISTED],
            interview=by_status[ApplicationStatus.INTERVIEW],
            offer=by_status[ApplicationStatus.OFFER],
            hired=by_status[ApplicationStatus.HIRED],
            rejected=by_status[ApplicationStatus.REJECTED],
            withdrawn=by_status[ApplicationStatus.WITHDRAWN],
        )
