from __future__ import annotations

from app.modules.interview.application.dto.interview_detail_response_dto import (
    InterviewDetailResponseDto,
    InterviewSessionResponseDto,
    InterviewViewerRole,
)
from app.modules.interview.application.dto.interview_response_dto import InterviewResponseDto
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.repositories.interview_read_repository import (
    InterviewListItem,
)


def _fields(interview: InterviewSchedule) -> dict[str, object]:
    return {
        "id": interview.id,
        "job_application_id": interview.job_application_id,
        "scheduled_at": interview.scheduled_at,
        "duration_minutes": interview.duration_minutes,
        "location": interview.location,
        "meeting_link": interview.meeting_link,
        "use_room": interview.use_room,
        "note": interview.note,
        "status": interview.status.value,
        "created_by_id": interview.created_by_id,
        "created_at": interview.created_at,
        "updated_at": interview.updated_at,
    }


class InterviewResponseMapper:
    @staticmethod
    def to_dto(interview: InterviewSchedule) -> InterviewResponseDto:
        return InterviewResponseDto(**_fields(interview))  # type: ignore[arg-type]

    @staticmethod
    def to_dto_list(interviews: list[InterviewSchedule]) -> list[InterviewResponseDto]:
        return [InterviewResponseMapper.to_dto(i) for i in interviews]


class InterviewDetailResponseMapper:
    @staticmethod
    def to_dto(
        item: InterviewListItem, viewer_role: InterviewViewerRole
    ) -> InterviewDetailResponseDto:
        return InterviewDetailResponseDto(
            **_fields(item.interview),  # type: ignore[arg-type]
            job_id=item.job_id,
            job_title=item.job_title,
            candidate_id=item.candidate_id,
            candidate_name=item.candidate_name,
            viewer_role=viewer_role,
            in_progress=bool(item.open_session_id),
        )

    @staticmethod
    def session_to_dto(session: InterviewSession) -> InterviewSessionResponseDto:
        return InterviewSessionResponseDto(
            id=session.id,
            interview_id=session.interview_id,
            started_at=session.started_at,
            ended_at=session.ended_at,
            started_by_id=session.started_by_id,
            monitoring_consent_at=session.monitoring_consent_at,
            status="IN_PROGRESS" if session.is_open() else "ENDED",
        )
