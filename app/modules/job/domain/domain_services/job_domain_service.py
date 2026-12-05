from __future__ import annotations

from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.exceptions.job_exceptions import (
    JobExpiredException,
    JobNotAcceptingApplicationsException,
    JobRemovedException,
)


class JobDomainService:
    """Cross-entity job rules. Framework-agnostic."""

    @staticmethod
    def validate_accepting_applications(job: Job) -> None:
        if not job.is_open:
            raise JobNotAcceptingApplicationsException()
        if job.is_expired:
            raise JobExpiredException()
        if job.is_deleted:
            raise JobRemovedException()
