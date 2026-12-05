from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.domain.unset import UNSET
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
from app.modules.interview.application.utils.interview_mail import (
    InterviewMailParams,
    build_interview_email,
)
from app.modules.interview.application.utils.notify_candidate import email_candidate
from app.modules.interview.application.utils.recruiter_interview_access import (
    load_owned_interview,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)

logger = logging.getLogger("RescheduleInterviewHandler")


@dataclass(frozen=True, kw_only=True)
class RescheduleInterviewInput:
    """Fields the client did not send stay ``UNSET`` and keep their current value;
    an explicit ``None`` clears the field."""

    scheduled_at: Any = UNSET
    location: Any = UNSET
    meeting_link: Any = UNSET
    use_room: Any = UNSET
    note: Any = UNSET
    duration_minutes: Any = UNSET


class RescheduleInterviewCommand(Command[InterviewResponseDto]):
    def __init__(
        self, recruiter_id: str, interview_id: str, input: RescheduleInterviewInput
    ) -> None:
        self.recruiter_id = recruiter_id
        self.interview_id = interview_id
        self.input = input


@command_handler(RescheduleInterviewCommand)
class RescheduleInterviewHandler(ICommandHandler[RescheduleInterviewCommand, InterviewResponseDto]):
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

    async def execute(self, command: RescheduleInterviewCommand) -> InterviewResponseDto:
        owned = await load_owned_interview(
            self._interviews,
            self._applications,
            self._jobs,
            interview_id=command.interview_id,
            recruiter_id=command.recruiter_id,
            denied_message="Only the job poster can reschedule this interview",
            denied_code="INTERVIEW_RESCHEDULE_ACCESS_DENIED",
        )
        interview, input = owned.interview, command.input

        # `input.scheduledAt ? new Date(...) : interview.scheduledAt`
        new_time = parse_iso_datetime(input.scheduled_at) if input.scheduled_at else None
        interview.reschedule(
            new_time or interview.scheduled_at,
            input.location,
            input.meeting_link,
            input.note,
            input.duration_minutes,
            input.use_room,
        )
        saved = await self._interviews.update(interview)

        await email_candidate(
            self._users,
            self._mail,
            logger,
            candidate_id=owned.application.user_id,
            interview_id=saved.id,
            build=lambda: build_interview_email(
                "rescheduled",
                InterviewMailParams(
                    job_title=owned.job.title,
                    scheduled_at=saved.scheduled_at,
                    location=saved.location,
                    meeting_link=saved.meeting_link,
                    use_room=saved.use_room,
                    note=saved.note,
                ),
            ),
        )
        return InterviewResponseMapper.to_dto(saved)
