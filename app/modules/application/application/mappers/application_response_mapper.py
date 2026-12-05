from __future__ import annotations

from app.modules.application.application.dto.application_response_dto import (
    ApplicationResponseDto,
)
from app.modules.application.domain.entities.job_application import JobApplication


class ApplicationResponseMapper:
    @staticmethod
    def to_dto(app: JobApplication) -> ApplicationResponseDto:
        return ApplicationResponseDto(
            id=app.id,
            status=app.status.value,
            cover_letter=app.cover_letter,
            user_id=app.user_id,
            job_id=app.job_id,
            cv_id=app.cv_id,
            created_at=app.created_at,
            updated_at=app.updated_at,
        )

    @staticmethod
    def to_dto_list(apps: list[JobApplication]) -> list[ApplicationResponseDto]:
        return [ApplicationResponseMapper.to_dto(a) for a in apps]
