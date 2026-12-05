from __future__ import annotations

from app.modules.job_alert.application.dto.saved_search_response_dto import (
    SavedSearchResponseDto,
)
from app.modules.job_alert.domain.entities.saved_search import SavedSearch


class SavedSearchResponseMapper:
    @staticmethod
    def to_dto(saved_search: SavedSearch) -> SavedSearchResponseDto:
        return SavedSearchResponseDto(
            id=saved_search.id,
            keyword=saved_search.keyword,
            location=saved_search.location,
            category_id=saved_search.category_id,
            employment_type=saved_search.employment_type,
            work_mode=saved_search.work_mode,
            created_at=saved_search.created_at,
        )

    @staticmethod
    def to_dto_list(saved_searches: list[SavedSearch]) -> list[SavedSearchResponseDto]:
        return [SavedSearchResponseMapper.to_dto(s) for s in saved_searches]
