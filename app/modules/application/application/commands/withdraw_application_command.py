from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.modules.application.application.dto.application_response_dto import (
    ApplicationResponseDto,
)
from app.modules.application.application.mappers.application_response_mapper import (
    ApplicationResponseMapper,
)
from app.modules.application.domain.exceptions.application_exceptions import (
    ApplicationOwnershipException,
    JobApplicationNotFoundException,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    CreateApplicationStatusHistoryInput,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.application.infrastructure.events.application_withdrawn_event import (
    APPLICATION_WITHDRAWN_EVENT,
    ApplicationWithdrawnEvent,
)


class WithdrawApplicationCommand(Command[ApplicationResponseDto]):
    def __init__(self, user_id: str, application_id: str) -> None:
        self.user_id = user_id
        self.application_id = application_id


@command_handler(WithdrawApplicationCommand)
class WithdrawApplicationHandler(
    ICommandHandler[WithdrawApplicationCommand, ApplicationResponseDto]
):
    def __init__(
        self, application_repository: IJobApplicationRepository, event_bus: EventBus
    ) -> None:
        self._applications = application_repository
        self._events = event_bus

    async def execute(self, command: WithdrawApplicationCommand) -> ApplicationResponseDto:
        application = await self._applications.find_by_id(command.application_id)
        if application is None:
            raise JobApplicationNotFoundException(command.application_id)

        if application.user_id != command.user_id:
            raise ApplicationOwnershipException()

        from_status = application.status
        application.withdraw()

        updated = await self._applications.update_with_status_history(
            application,
            CreateApplicationStatusHistoryInput(
                application_id=application.id,
                from_status=from_status,
                to_status=application.status,
                changed_by_id=command.user_id,
                note=None,
            ),
        )

        # After the atomic update: never announce a withdrawal that didn't commit.
        self._events.emit(
            APPLICATION_WITHDRAWN_EVENT,
            ApplicationWithdrawnEvent(
                application_id=updated.id, candidate_id=updated.user_id, job_id=updated.job_id
            ),
        )
        return ApplicationResponseMapper.to_dto(updated)
