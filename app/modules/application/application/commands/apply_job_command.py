from __future__ import annotations

import asyncio
from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.database.errors import is_unique_violation
from app.common.events.event_bus import EventBus
from app.modules.application.application.dto.application_response_dto import (
    ApplicationResponseDto,
)
from app.modules.application.application.mappers.application_response_mapper import (
    ApplicationResponseMapper,
)
from app.modules.application.application.ports.cv_lookup_port import ICvLookupPort
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.exceptions.application_exceptions import (
    AlreadyAppliedException,
    CvNotPublishedException,
    CvOwnershipException,
    JobNotAcceptingApplicationsException,
    JobPostingExpiredException,
    JobPostingRemovedException,
    ReferencedCvDeletedException,
    ReferencedCvNotFoundException,
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.application.infrastructure.events.job_applied_event import (
    JOB_APPLIED_EVENT,
    JobAppliedEvent,
)


@dataclass(kw_only=True)
class ApplyJobInput:
    job_id: str
    cv_id: str
    cover_letter: str | None = None


class ApplyJobCommand(Command[ApplicationResponseDto]):
    def __init__(self, user_id: str, input: ApplyJobInput) -> None:
        self.user_id = user_id
        self.input = input


@command_handler(ApplyJobCommand)
class ApplyJobHandler(ICommandHandler[ApplyJobCommand, ApplicationResponseDto]):
    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        job_lookup: IJobLookupPort,
        cv_lookup: ICvLookupPort,
        event_bus: EventBus,
    ) -> None:
        self._applications = application_repository
        self._jobs = job_lookup
        self._cvs = cv_lookup
        self._events = event_bus

    async def execute(self, command: ApplyJobCommand) -> ApplicationResponseDto:
        user_id, input = command.user_id, command.input
        job, cv = await asyncio.gather(
            self._jobs.find_by_id(input.job_id), self._cvs.find_by_id(input.cv_id)
        )

        if job is None:
            raise ReferencedJobNotFoundException(input.job_id)
        if cv is None:
            raise ReferencedCvNotFoundException(input.cv_id)

        # The job must be accepting applications...
        if not job.is_open:
            raise JobNotAcceptingApplicationsException()
        if job.is_expired:
            raise JobPostingExpiredException()
        if job.is_deleted:
            raise JobPostingRemovedException()

        # ...and the CV ready to be applied with.
        if not cv.is_published:
            raise CvNotPublishedException()
        if cv.is_deleted:
            raise ReferencedCvDeletedException()
        if cv.user_id != user_id:
            raise CvOwnershipException()

        if await self._applications.find_by_user_id_and_job_id(user_id, input.job_id):
            raise AlreadyAppliedException()

        application = JobApplication(
            user_id=user_id,
            job_id=input.job_id,
            cv_id=input.cv_id,
            cover_letter=input.cover_letter,
        )

        # The check above is check-then-insert, not atomic: two near-simultaneous
        # requests can both pass it. The unique (userId, jobId) constraint stops
        # the duplicate row; this turns it into the intended domain error.
        try:
            saved = await self._applications.save(application)
        except Exception as error:
            if is_unique_violation(error):
                raise AlreadyAppliedException() from None
            raise

        self._events.emit(
            JOB_APPLIED_EVENT,
            JobAppliedEvent(
                application_id=saved.id,
                user_id=user_id,
                job_id=input.job_id,
                cv_id=input.cv_id,
                recruiter_id=job.posted_by_id,
                job_title=job.title,
            ),
        )
        return ApplicationResponseMapper.to_dto(saved)
