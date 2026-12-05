from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.application.utils.load_owned_application import (
    load_application_owned_by,
)
from app.modules.application.domain.exceptions.application_exceptions import (
    ApplicationNoteNotFoundException,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


class DeleteApplicationNoteCommand(Command[None]):
    def __init__(self, recruiter_id: str, application_id: str, note_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id
        self.note_id = note_id


@command_handler(DeleteApplicationNoteCommand)
class DeleteApplicationNoteHandler(ICommandHandler[DeleteApplicationNoteCommand, None]):
    """Deletes one internal note. Job owner only."""

    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        annotation_repository: IApplicationAnnotationRepository,
        job_lookup: IJobLookupPort,
    ) -> None:
        self._applications = application_repository
        self._annotations = annotation_repository
        self._jobs = job_lookup

    async def execute(self, command: DeleteApplicationNoteCommand) -> None:
        # Ownership is checked on the application named in the URL...
        await load_application_owned_by(
            self._applications, self._jobs, command.application_id, command.recruiter_id
        )

        # ...so the note must belong to that same application. Otherwise owning
        # one application would let you delete notes on someone else's by id.
        # Reported as "not found" either way, revealing nothing about other notes.
        note = await self._annotations.find_note(command.note_id)
        if note is None or note.application_id != command.application_id:
            raise ApplicationNoteNotFoundException(command.note_id)

        await self._annotations.delete_note(command.note_id)
