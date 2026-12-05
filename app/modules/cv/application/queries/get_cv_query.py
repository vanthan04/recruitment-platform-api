from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.cv.application.dto.cv_response_dto import CvResponseDto
from app.modules.cv.application.mappers.cv_response_mapper import CvResponseMapper
from app.modules.cv.application.queries.cv_access import ensure_can_read
from app.modules.cv.domain.exceptions.cv_exceptions import CvNotFoundException
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


class GetCvQuery(Query[CvResponseDto]):
    def __init__(self, requester_id: str, cv_id: str) -> None:
        self.requester_id = requester_id
        self.cv_id = cv_id


@query_handler(GetCvQuery)
class GetCvHandler(IQueryHandler[GetCvQuery, CvResponseDto]):
    def __init__(self, cv_repository: ICvRepository) -> None:
        self._cvs = cv_repository

    async def execute(self, query: GetCvQuery) -> CvResponseDto:
        cv = await self._cvs.find_by_id(query.cv_id)
        if cv is None:
            raise CvNotFoundException(query.cv_id)
        await ensure_can_read(self._cvs, cv, query.requester_id)
        return CvResponseMapper.to_dto(cv)
