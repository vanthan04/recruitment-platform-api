from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.common.utils.ownership import ensure_owner
from app.modules.application.application.dto.application_response_dto import (
    ApplicationResponseDto,
)
from app.modules.application.application.mappers.application_response_mapper import (
    ApplicationResponseMapper,
)
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.domain.exceptions.application_exceptions import (
    JobApplicationNotFoundException,
    ReferencedJobNotFoundException,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    CreateApplicationStatusHistoryInput,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus
from app.modules.application.infrastructure.events.application_status_changed_event import (
    APPLICATION_STATUS_CHANGED_EVENT,
    ApplicationStatusChangedEvent,
)


class UpdateApplicationStatusCommand(Command[ApplicationResponseDto]):
    def __init__(
        self,
        recruiter_id: str,
        application_id: str,
        status: ApplicationStatus,
        note: str | None = None,
    ) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id
        self.status = status
        self.note = note


@command_handler(UpdateApplicationStatusCommand)
class UpdateApplicationStatusHandler(
    ICommandHandler[UpdateApplicationStatusCommand, ApplicationResponseDto]
):
    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        job_lookup: IJobLookupPort,
        event_bus: EventBus,
    ) -> None:
        self._applications = application_repository
        self._jobs = job_lookup
        self._events = event_bus

    async def execute(self, command: UpdateApplicationStatusCommand) -> ApplicationResponseDto:
        application = await self._applications.find_by_id(command.application_id)
        if application is None:
            raise JobApplicationNotFoundException(command.application_id)

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            raise ReferencedJobNotFoundException(application.job_id)

        ensure_owner(
            job.posted_by_id,
            command.recruiter_id,
            "Only the job poster can update status",
            "APPLICATION_STATUS_UPDATE_ACCESS_DENIED",
        )

        from_status = application.status
        application.transition_to(command.status)

        updated = await self._applications.update_with_status_history(
            application,
            CreateApplicationStatusHistoryInput(
                application_id=application.id,
                from_status=from_status,
                to_status=application.status,
                changed_by_id=command.recruiter_id,
                note=command.note,
            ),
        )

        self._events.emit(
            APPLICATION_STATUS_CHANGED_EVENT,
            ApplicationStatusChangedEvent(
                application_id=updated.id,
                candidate_id=updated.user_id,
                job_id=job.id,
                job_title=job.title,
                status=updated.status.value,
            ),
        )
        return ApplicationResponseMapper.to_dto(updated)
