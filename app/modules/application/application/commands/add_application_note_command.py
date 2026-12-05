from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.application.application.dto.application_note_dto import ApplicationNoteDto
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.application.utils.load_owned_application import (
    load_application_owned_by,
)
from app.modules.application.domain.exceptions.application_exceptions import (
    ApplicationNoteInvalidException,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    APPLICATION_NOTE_MAX_LENGTH,
    CreateApplicationNoteInput,
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)


class AddApplicationNoteCommand(Command[ApplicationNoteDto]):
    def __init__(self, recruiter_id: str, application_id: str, content: str) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id
        self.content = content


@command_handler(AddApplicationNoteCommand)
class AddApplicationNoteHandler(ICommandHandler[AddApplicationNoteCommand, ApplicationNoteDto]):
    """Adds an internal note to an application. Job owner only; allowed at any
    status (a note after a rejection is still useful), never shown to the candidate."""

    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        annotation_repository: IApplicationAnnotationRepository,
        job_lookup: IJobLookupPort,
    ) -> None:
        self._applications = application_repository
        self._annotations = annotation_repository
        self._jobs = job_lookup

    async def execute(self, command: AddApplicationNoteCommand) -> ApplicationNoteDto:
        await load_application_owned_by(
            self._applications, self._jobs, command.application_id, command.recruiter_id
        )

        # The DTO already rejects an empty string; this also catches whitespace
        # only, and is the rule for any caller that isn't the HTTP layer.
        trimmed = _js_trim(command.content)
        if not trimmed:
            raise ApplicationNoteInvalidException("A note cannot be empty")
        if _utf16_length(trimmed) > APPLICATION_NOTE_MAX_LENGTH:
            raise ApplicationNoteInvalidException(
                f"A note cannot be longer than {APPLICATION_NOTE_MAX_LENGTH} characters"
            )

        note = await self._annotations.create_note(
            CreateApplicationNoteInput(
                application_id=command.application_id,
                author_id=command.recruiter_id,
                content=trimmed,
            )
        )
        return ApplicationNoteDto.from_record(note)


def _js_trim(value: str) -> str:
    """JS ``String.prototype.trim``: bare ``str.strip()`` would also strip
    U+001C..U+001F and U+0085, which JS keeps."""
    return value.strip(_JS_WHITESPACE)


def _utf16_length(value: str) -> int:
    """JS ``string.length``: UTF-16 code units, so an emoji counts as 2."""
    return len(value.encode("utf-16-le")) // 2


_JS_WHITESPACE = (
    "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
    "\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
