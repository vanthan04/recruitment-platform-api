"""Port of the interview infrastructure specs: the schedule/session infra
repositories (the video room and its signaling were dropped: online
interviews are a Google Meet link)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.common.utils.time import utcnow
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewSessionAlreadyOpenException,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from app.modules.interview.infrastructure.repositories.interview_schedule_infra_repository import (
    InterviewScheduleInfraRepository,
)
from app.modules.interview.infrastructure.repositories.interview_session_infra_repository import (
    InterviewSessionInfraRepository,
)
from tests.unit.interview.helpers import in_hours

# ─── InterviewScheduleInfraRepository ───────────────────────


def schedule_row(interview: InterviewSchedule) -> SimpleNamespace:
    return SimpleNamespace(
        id=interview.id,
        scheduled_at=interview.scheduled_at,
        duration_minutes=None,
        location=interview.location,
        meeting_link=interview.meeting_link,
        note=None,
        status=interview.status.value,
        reminder_sent_at=None,
        created_at=interview.created_at,
        updated_at=interview.updated_at,
        job_application_id=interview.job_application_id,
        created_by_id=None,
    )


class TestInterviewScheduleInfraRepository:
    async def test_update_persists_and_maps_back_the_meet_link(self) -> None:
        interview = InterviewSchedule(
            id="interview-1",
            job_application_id="app-1",
            scheduled_at=in_hours(1),
            meeting_link="https://meet.google.com/abc-defg-hij",
            status=InterviewStatus.CANCELLED,
        )
        sqlalchemy = MagicMock()
        sqlalchemy.update = AsyncMock(return_value=schedule_row(interview))

        saved = await InterviewScheduleInfraRepository(sqlalchemy).update(interview)

        sqlalchemy.update.assert_awaited_once()
        data = sqlalchemy.update.call_args.args[1]
        assert data["meeting_link"] == "https://meet.google.com/abc-defg-hij"
        assert "use_room" not in data
        assert saved.meeting_link == "https://meet.google.com/abc-defg-hij"
        assert saved.status == InterviewStatus.CANCELLED

    async def test_claim_reminder_reports_whether_a_row_was_claimed(self) -> None:
        sqlalchemy = MagicMock()
        repository = InterviewScheduleInfraRepository(sqlalchemy)
        at = utcnow()

        sqlalchemy.claim_reminder = AsyncMock(return_value=1)
        assert await repository.claim_reminder("interview-1", at, at) is True
        sqlalchemy.claim_reminder = AsyncMock(return_value=0)
        assert await repository.claim_reminder("interview-1", at, at) is False


# ─── InterviewSessionInfraRepository ────────────────────────


def unique_violation(constraint: str) -> IntegrityError:
    return IntegrityError(
        "INSERT INTO interview_sessions ...",
        {},
        SimpleNamespace(sqlstate="23505", constraint_name=constraint),
    )


def session_row(session: InterviewSession) -> SimpleNamespace:
    return SimpleNamespace(
        id=session.id,
        interview_id="interview-1",
        started_at=session.started_at,
        ended_at=session.ended_at,
        started_by_id=None,
        created_at=session.created_at,
    )


class TestInterviewSessionInfraRepository:
    @pytest.fixture
    def sqlalchemy(self) -> MagicMock:
        mock = MagicMock()
        mock.create = AsyncMock()
        mock.update = AsyncMock()
        return mock

    @pytest.fixture
    def repository(self, sqlalchemy: MagicMock) -> InterviewSessionInfraRepository:
        return InterviewSessionInfraRepository(sqlalchemy)

    @staticmethod
    def session() -> InterviewSession:
        return InterviewSession(interview_id="interview-1")

    async def test_save_maps_the_open_session_index_violation(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        sqlalchemy.create.side_effect = unique_violation("interview_sessions_open_unique")
        with pytest.raises(InterviewSessionAlreadyOpenException):
            await repository.save(self.session())

    async def test_save_does_not_swallow_any_other_unique_violation(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        other = unique_violation("interview_sessions_pkey")
        sqlalchemy.create.side_effect = other
        with pytest.raises(IntegrityError) as raised:
            await repository.save(self.session())
        assert raised.value is other

    async def test_save_does_not_swallow_non_database_errors(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        boom = RuntimeError("db down")
        sqlalchemy.create.side_effect = boom
        with pytest.raises(RuntimeError) as raised:
            await repository.save(self.session())
        assert raised.value is boom

    async def test_update_writes_only_the_end_time(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        ended = self.session()
        ended.end()
        sqlalchemy.update.return_value = session_row(ended)

        saved = await repository.update(ended)

        sqlalchemy.update.assert_awaited_once_with(ended.id, {"ended_at": ended.ended_at})
        assert saved.ended_at == ended.ended_at
