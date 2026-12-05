from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.interview.application.dto.interview_response_dto import InterviewResponseDto
from app.modules.interview.application.mappers.interview_response_mapper import (
    InterviewResponseMapper,
)
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
)
from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
from app.modules.interview.application.utils.recruiter_interview_access import (
    load_owned_interview,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)


class MarkInterviewNoShowCommand(Command[InterviewResponseDto]):
    def __init__(self, recruiter_id: str, interview_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.interview_id = interview_id


@command_handler(MarkInterviewNoShowCommand)
class MarkInterviewNoShowHandler(ICommandHandler[MarkInterviewNoShowCommand, InterviewResponseDto]):
    def __init__(
        self,
        interview_repository: IInterviewScheduleRepository,
        application_lookup: IInterviewApplicationLookupPort,
        job_lookup: IInterviewJobLookupPort,
    ) -> None:
        self._interviews = interview_repository
        self._applications = application_lookup
        self._jobs = job_lookup

    async def execute(self, command: MarkInterviewNoShowCommand) -> InterviewResponseDto:
        owned = await load_owned_interview(
            self._interviews,
            self._applications,
            self._jobs,
            interview_id=command.interview_id,
            recruiter_id=command.recruiter_id,
            denied_message="Only the job poster can mark this interview as no-show",
            denied_code="INTERVIEW_NO_SHOW_ACCESS_DENIED",
        )
        owned.interview.mark_no_show()
        saved = await self._interviews.update(owned.interview)
        return InterviewResponseMapper.to_dto(saved)
