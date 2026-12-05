from __future__ import annotations

from app.modules.cv.application.dto.cv_response_dto import CvResponseDto
from app.modules.cv.domain.entities.cv import Cv


class CvResponseMapper:
    @staticmethod
    def to_dto(cv: Cv) -> CvResponseDto:
        return CvResponseDto(
            id=cv.id,
            title=cv.title,
            original_name=cv.original_name,
            file_type=cv.file_type.value,
            mime_type=cv.mime_type,
            file_size=cv.file_size,
            status=cv.status.value,
            created_at=cv.created_at,
            updated_at=cv.updated_at,
            user_id=cv.user_id,
        )

    @staticmethod
    def to_dto_list(cvs: list[Cv]) -> list[CvResponseDto]:
        return [CvResponseMapper.to_dto(cv) for cv in cvs]
