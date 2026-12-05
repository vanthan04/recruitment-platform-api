from __future__ import annotations

from app.common.utils.pagination import normalize_pagination
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
    InterviewListItem,
    ListInterviewsFilter,
    PaginatedInterviewItems,
)
from app.modules.interview.infrastructure.persistence.mappers.interview_mappers import (
    InterviewScheduleMapper,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_read_sqlalchemy_repository import (  # noqa: E501
    InterviewItemRow,
    InterviewReadSqlAlchemyRepository,
)


def _to_item(row: InterviewItemRow) -> InterviewListItem:
    return InterviewListItem(
        interview=InterviewScheduleMapper.to_domain(row.schedule),
        job_id=row.job_id,
        job_title=row.job_title,
        candidate_id=row.candidate_id,
        candidate_name=row.candidate_name,
        recruiter_id=row.recruiter_id,
        application_status=row.application_status,
        open_session_id=row.open_session_id,
    )


class InterviewReadInfraRepository(IInterviewReadRepository):
    def __init__(self, read_sqlalchemy: InterviewReadSqlAlchemyRepository) -> None:
        self._reads = read_sqlalchemy

    async def find_item_by_id(self, id: str) -> InterviewListItem | None:
        row = await self._reads.find_item_by_id(id)
        return _to_item(row) if row else None

    async def find_for_participant(self, filter: ListInterviewsFilter) -> PaginatedInterviewItems:
        paging = normalize_pagination(filter.page, filter.limit)
        rows, total = await self._reads.find_for_participant(
            user_id=filter.user_id,
            status=filter.status,
            upcoming=filter.upcoming,
            in_progress=filter.in_progress,
            skip=paging.skip,
            take=paging.limit,
        )
        return PaginatedInterviewItems(items=[_to_item(r) for r in rows], total=total)
