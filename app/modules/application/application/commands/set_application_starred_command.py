from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.dtos.base_dto import ResponseModel
from app.common.utils.time import utcnow
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.application.utils.load_owned_application import (
    load_application_owned_by,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


class SetApplicationStarredResult(ResponseModel):
    is_starred: bool


class SetApplicationStarredCommand(Command[SetApplicationStarredResult]):
    def __init__(self, recruiter_id: str, application_id: str, starred: bool) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id
        self.starred = starred


@command_handler(SetApplicationStarredCommand)
class SetApplicationStarredHandler(
    ICommandHandler[SetApplicationStarredCommand, SetApplicationStarredResult]
):
    """Stars or unstars an application. Job owner only; idempotent (setting the
    state it already has is fine), allowed at any status."""

    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        annotation_repository: IApplicationAnnotationRepository,
        job_lookup: IJobLookupPort,
    ) -> None:
        self._applications = application_repository
        self._annotations = annotation_repository
        self._jobs = job_lookup

    async def execute(self, command: SetApplicationStarredCommand) -> SetApplicationStarredResult:
        await load_application_owned_by(
            self._applications, self._jobs, command.application_id, command.recruiter_id
        )
        await self._annotations.set_starred(
            command.application_id, utcnow() if command.starred else None
        )
        return SetApplicationStarredResult(is_starred=command.starred)
