from __future__ import annotations

import logging
from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.ownership import ensure_owner
from app.common.utils.time import utcnow
from app.common.validators.rules import parse_iso_datetime
from app.modules.interview.application.dto.interview_response_dto import InterviewResponseDto
from app.modules.interview.application.mappers.interview_response_mapper import (
    InterviewResponseMapper,
)
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
)
from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
from app.modules.interview.application.ports.mail_port import IInterviewMailPort
from app.modules.interview.application.ports.user_lookup_port import IInterviewUserLookupPort
from app.modules.interview.application.utils.ensure_application_interviewable import (
    ensure_application_interviewable,
)
from app.modules.interview.application.utils.interview_mail import (
    InterviewMailParams,
    build_interview_email,
)
from app.modules.interview.application.utils.notify_candidate import email_candidate
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewAlreadyScheduledException,
    InterviewApplicationNotFoundException,
    InterviewJobNotFoundException,
    InterviewTimeInPastException,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)

logger = logging.getLogger("ScheduleInterviewHandler")


@dataclass(frozen=True, kw_only=True)
class ScheduleInterviewInput:
    job_application_id: str
    scheduled_at: str
    """ISO-8601, as the client sent it."""
    location: str | None = None
    meeting_link: str | None = None
    use_room: bool | None = None
    note: str | None = None
    duration_minutes: int | None = None


class ScheduleInterviewCommand(Command[InterviewResponseDto]):
    def __init__(self, recruiter_id: str, input: ScheduleInterviewInput) -> None:
        self.recruiter_id = recruiter_id
        self.input = input


@command_handler(ScheduleInterviewCommand)
class ScheduleInterviewHandler(ICommandHandler[ScheduleInterviewCommand, InterviewResponseDto]):
    def __init__(
        self,
        interview_repository: IInterviewScheduleRepository,
        application_lookup: IInterviewApplicationLookupPort,
        job_lookup: IInterviewJobLookupPort,
        user_lookup: IInterviewUserLookupPort,
        mail_port: IInterviewMailPort,
    ) -> None:
        self._interviews = interview_repository
        self._applications = application_lookup
        self._jobs = job_lookup
        self._users = user_lookup
        self._mail = mail_port

    async def execute(self, command: ScheduleInterviewCommand) -> InterviewResponseDto:
        input = command.input
        application = await self._applications.find_by_id(input.job_application_id)
        if application is None:
            raise InterviewApplicationNotFoundException(input.job_application_id)
        ensure_application_interviewable(application.status)

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            raise InterviewJobNotFoundException(application.job_id)

        ensure_owner(
            job.posted_by_id,
            command.recruiter_id,
            "Only the job poster can schedule interviews for this application",
            "INTERVIEW_SCHEDULE_ACCESS_DENIED",
        )

        scheduled_at = parse_iso_datetime(input.scheduled_at)
        if scheduled_at is None or scheduled_at <= utcnow():
            raise InterviewTimeInPastException()

        # Retrying a request that actually succeeded (e.g. after the mail send
        # below failed) must not silently create a second, conflicting
        # interview for the same application.
        existing = await self._interviews.find_by_application_id(input.job_application_id)
        if any(i.is_active() for i in existing):
            raise InterviewAlreadyScheduledException()

        interview = InterviewSchedule(
            job_application_id=input.job_application_id,
            scheduled_at=scheduled_at,
            location=input.location,
            meeting_link=input.meeting_link,
            use_room=input.use_room or False,
            note=input.note,
            duration_minutes=input.duration_minutes,
            created_by_id=command.recruiter_id,
        )
        saved = await self._interviews.save(interview)

        # The interview is already committed — a mail failure is a notification
        # problem, not a reason to report this request as failed (which would
        # also invite a retry that trips the already-scheduled guard above).
        await email_candidate(
            self._users,
            self._mail,
            logger,
            candidate_id=application.user_id,
            interview_id=saved.id,
            build=lambda: build_interview_email(
                "scheduled",
                InterviewMailParams(
                    job_title=job.title,
                    scheduled_at=saved.scheduled_at,
                    location=saved.location,
                    meeting_link=saved.meeting_link,
                    use_room=saved.use_room,
                    note=saved.note,
                ),
            ),
        )
        return InterviewResponseMapper.to_dto(saved)
