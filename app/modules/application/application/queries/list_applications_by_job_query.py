from __future__ import annotations

import asyncio
from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.ownership import ensure_owner
from app.common.utils.pagination import normalize_pagination
from app.modules.application.application.dto.application_response_dto import (
    ApplicationCandidateSummaryDto,
    RecruiterApplicationDto,
)
from app.modules.application.application.mappers.application_response_mapper import (
    ApplicationResponseMapper,
)
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.application.ports.user_lookup_port import (
    IApplicationUserLookupPort,
)
from app.modules.application.domain.exceptions.application_exceptions import (
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


@dataclass
class ListApplicationsByJobResult:
    applications: list[RecruiterApplicationDto]
    total: int
    page: int
    limit: int


class ListApplicationsByJobQuery(Query[ListApplicationsByJobResult]):
    def __init__(self, recruiter_id: str, job_id: str, page: int = 1, limit: int = 20) -> None:
        self.recruiter_id = recruiter_id
        self.job_id = job_id
        self.page = page
        self.limit = limit


@query_handler(ListApplicationsByJobQuery)
class ListApplicationsByJobHandler(
    IQueryHandler[ListApplicationsByJobQuery, ListApplicationsByJobResult]
):
    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        job_lookup: IJobLookupPort,
        user_lookup: IApplicationUserLookupPort,
        annotation_repository: IApplicationAnnotationRepository,
    ) -> None:
        self._applications = application_repository
        self._jobs = job_lookup
        self._users = user_lookup
        self._annotations = annotation_repository

    async def execute(self, query: ListApplicationsByJobQuery) -> ListApplicationsByJobResult:
        job = await self._jobs.find_by_id(query.job_id)
        if job is None:
            raise ReferencedJobNotFoundException(query.job_id)

        ensure_owner(
            job.posted_by_id,
            query.recruiter_id,
            "Only the job poster can view applications",
            "APPLICATION_LIST_ACCESS_DENIED",
        )

        p = normalize_pagination(query.page, query.limit)
        result = await self._applications.find_all_by_job_id(
            query.job_id, skip=p.skip, take=p.limit
        )
        dtos = ApplicationResponseMapper.to_dto_list(result.applications)

        # One batched lookup for every candidate on this page, and one query for
        # the recruiter-private stars, instead of one round trip per application.
        candidates, starred_ids = await asyncio.gather(
            self._users.find_many_by_ids([dto.user_id for dto in dtos]),
            self._annotations.find_starred_application_ids([dto.id for dto in dtos]),
        )

        applications: list[RecruiterApplicationDto] = []
        for dto in dtos:
            fields = {name: getattr(dto, name) for name in dto.model_fields_set}
            candidate = candidates.get(dto.user_id)
            if candidate is not None:
                fields["candidate"] = ApplicationCandidateSummaryDto(
                    id=candidate.id,
                    full_name=candidate.full_name,
                    avatar_url=candidate.avatar_url,
                )
            applications.append(RecruiterApplicationDto(**fields, is_starred=dto.id in starred_ids))

        return ListApplicationsByJobResult(
            applications=applications, total=result.total, page=p.page, limit=p.limit
        )
