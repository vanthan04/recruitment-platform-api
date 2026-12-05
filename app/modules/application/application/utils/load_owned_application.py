from __future__ import annotations

from app.common.utils.ownership import ensure_owner
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.exceptions.application_exceptions import (
    JobApplicationNotFoundException,
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


async def load_application_owned_by(
    applications: IJobApplicationRepository,
    job_lookup: IJobLookupPort,
    application_id: str,
    recruiter_id: str,
) -> JobApplication:
    """Loads an application for an action only the job's poster may take
    (reading or writing its notes and star), refusing everyone else, including
    the candidate who submitted it: this data is recruiter-private."""
    application = await applications.find_by_id(application_id)
    if application is None:
        raise JobApplicationNotFoundException(application_id)

    job = await job_lookup.find_by_id(application.job_id)
    if job is None:
        raise ReferencedJobNotFoundException(application.job_id)

    ensure_owner(
        job.posted_by_id,
        recruiter_id,
        "Only the job poster can see or change this application's notes and star",
        "APPLICATION_ANNOTATION_ACCESS_DENIED",
    )
    return application
