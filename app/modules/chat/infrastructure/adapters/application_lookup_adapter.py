from __future__ import annotations

from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.chat.application.ports.application_lookup_port import (
    ChatApplicationLookupResult,
    IChatApplicationLookupPort,
)


def _to_result(application: JobApplication) -> ChatApplicationLookupResult:
    return ChatApplicationLookupResult(
        id=application.id,
        status=application.status.value,
        user_id=application.user_id,
        job_id=application.job_id,
    )


class ChatApplicationLookupAdapter(IChatApplicationLookupPort):
    def __init__(self, application_repository: IJobApplicationRepository) -> None:
        self._applications = application_repository

    async def find_by_id(self, application_id: str) -> ChatApplicationLookupResult | None:
        application = await self._applications.find_by_id(application_id)
        return _to_result(application) if application else None

    async def find_many_by_ids(
        self, application_ids: list[str]
    ) -> dict[str, ChatApplicationLookupResult]:
        applications = await self._applications.find_by_ids(list(dict.fromkeys(application_ids)))
        return {a.id: _to_result(a) for a in applications}
