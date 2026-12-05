from __future__ import annotations

from dataclasses import dataclass

from app.common.utils.ownership import ensure_owner
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
    InterviewApplicationLookupResult,
)
from app.modules.interview.application.ports.job_lookup_port import (
    IInterviewJobLookupPort,
    InterviewJobLookupResult,
)
from app.modules.interview.application.utils.ensure_application_interviewable import (
    ensure_application_interviewable,
)
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewApplicationNotFoundException,
    InterviewJobNotFoundException,
    InterviewNotFoundException,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)


@dataclass(frozen=True)
class OwnedInterview:
    interview: InterviewSchedule
    application: InterviewApplicationLookupResult
    job: InterviewJobLookupResult


async def load_owned_interview(
    interviews: IInterviewScheduleRepository,
    applications: IInterviewApplicationLookupPort,
    jobs: IInterviewJobLookupPort,
    *,
    interview_id: str,
    recruiter_id: str,
    denied_message: str,
    denied_code: str,
) -> OwnedInterview:
    """The checks every recruiter-side command runs, in the Nest handlers' order:
    the interview, its application (which must not be in a final status), the
    job, then that the requester posted the job."""
    interview = await interviews.find_by_id(interview_id)
    if interview is None:
        raise InterviewNotFoundException(interview_id)

    application = await applications.find_by_id(interview.job_application_id)
    if application is None:
        raise InterviewApplicationNotFoundException(interview.job_application_id)
    ensure_application_interviewable(application.status)

    job = await jobs.find_by_id(application.job_id)
    if job is None:
        raise InterviewJobNotFoundException(application.job_id)

    ensure_owner(job.posted_by_id, recruiter_id, denied_message, denied_code)
    return OwnedInterview(interview=interview, application=application, job=job)
