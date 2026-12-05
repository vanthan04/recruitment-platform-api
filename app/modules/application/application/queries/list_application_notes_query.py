from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.application.application.dto.application_note_dto import ApplicationNoteDto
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


class ListApplicationNotesQuery(Query[list[ApplicationNoteDto]]):
    def __init__(self, recruiter_id: str, application_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id


@query_handler(ListApplicationNotesQuery)
class ListApplicationNotesHandler(
    IQueryHandler[ListApplicationNotesQuery, list[ApplicationNoteDto]]
):
    """The recruiter's internal notes on an application, newest first. Job owner only."""

    def __init__(
        self,
        application_repository: IJobApplicationRepository,
        annotation_repository: IApplicationAnnotationRepository,
        job_lookup: IJobLookupPort,
    ) -> None:
        self._applications = application_repository
        self._annotations = annotation_repository
        self._jobs = job_lookup

    async def execute(self, query: ListApplicationNotesQuery) -> list[ApplicationNoteDto]:
        await load_application_owned_by(
            self._applications, self._jobs, query.application_id, query.recruiter_id
        )
        notes = await self._annotations.find_notes(query.application_id)
        return [ApplicationNoteDto.from_record(note) for note in notes]
