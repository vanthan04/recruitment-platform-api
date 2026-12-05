from __future__ import annotations

from app.modules.application.domain.repositories.application_status_history_repository import (
    ApplicationStatusHistoryEntry,
    CreateApplicationStatusHistoryInput,
    IApplicationStatusHistoryRepository,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus
from app.modules.application.infrastructure.persistence.sqlalchemy.application_status_history_sqlalchemy_repository import (  # noqa: E501
    ApplicationStatusHistorySqlAlchemyRepository,
)


class ApplicationStatusHistoryInfraRepository(IApplicationStatusHistoryRepository):
    def __init__(self, history_sqlalchemy: ApplicationStatusHistorySqlAlchemyRepository) -> None:
        self._history = history_sqlalchemy

    async def create(self, input: CreateApplicationStatusHistoryInput) -> None:
        await self._history.create(
            {
                "application_id": input.application_id,
                "from_status": input.from_status.value if input.from_status else None,
                "to_status": input.to_status.value,
                "changed_by_id": input.changed_by_id,
                "note": input.note,
            }
        )

    async def find_by_application_id(
        self, application_id: str
    ) -> list[ApplicationStatusHistoryEntry]:
        return [
            ApplicationStatusHistoryEntry(
                id=raw.id,
                from_status=ApplicationStatus(raw.from_status) if raw.from_status else None,
                to_status=ApplicationStatus(raw.to_status),
                note=raw.note,
                changed_by_id=raw.changed_by_id,
                created_at=raw.created_at,
            )
            for raw in await self._history.find_by_application_id(application_id)
        ]
