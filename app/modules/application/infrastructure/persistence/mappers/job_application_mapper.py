from __future__ import annotations

from typing import Any

from app.common.database.models import JobApplicationModel
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.value_objects.application_status import ApplicationStatus


class JobApplicationMapper:
    """Only the application's own columns: the star is not part of the entity
    (see IApplicationAnnotationRepository)."""

    @staticmethod
    def to_domain(raw: JobApplicationModel) -> JobApplication:
        return JobApplication(
            id=raw.id,
            status=ApplicationStatus(raw.status),
            cover_letter=raw.cover_letter,
            user_id=raw.user_id,
            job_id=raw.job_id,
            cv_id=raw.cv_id,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )

    @staticmethod
    def to_persistence(app: JobApplication) -> dict[str, Any]:
        return {
            "status": app.status.value,
            "cover_letter": app.cover_letter,
            "user_id": app.user_id,
            "job_id": app.job_id,
            "cv_id": app.cv_id,
        }
