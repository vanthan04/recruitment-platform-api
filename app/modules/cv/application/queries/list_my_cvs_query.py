from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.cv.application.dto.cv_response_dto import CvResponseDto
from app.modules.cv.application.mappers.cv_response_mapper import CvResponseMapper
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


class ListMyCvsQuery(Query[list[CvResponseDto]]):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


@query_handler(ListMyCvsQuery)
class ListMyCvsHandler(IQueryHandler[ListMyCvsQuery, list[CvResponseDto]]):
    def __init__(self, cv_repository: ICvRepository) -> None:
        self._cvs = cv_repository

    async def execute(self, query: ListMyCvsQuery) -> list[CvResponseDto]:
        return CvResponseMapper.to_dto_list(await self._cvs.find_all_by_user_id(query.user_id))
