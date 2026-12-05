from __future__ import annotations

from typing import Any

from app.common.database.models import InterviewScheduleModel, InterviewSessionModel
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus


class InterviewScheduleMapper:
    @staticmethod
    def to_domain(raw: InterviewScheduleModel) -> InterviewSchedule:
        return InterviewSchedule(
            id=raw.id,
            scheduled_at=raw.scheduled_at,
            duration_minutes=raw.duration_minutes,
            location=raw.location,
            meeting_link=raw.meeting_link,
            use_room=raw.use_room,
            note=raw.note,
            status=InterviewStatus(raw.status),
            job_application_id=raw.job_application_id,
            created_by_id=raw.created_by_id,
            reminder_sent_at=raw.reminder_sent_at,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )

    @staticmethod
    def to_persistence(interview: InterviewSchedule) -> dict[str, Any]:
        """The writable columns; ``createdAt``/``updatedAt`` are the DB's."""
        return {
            "scheduled_at": interview.scheduled_at,
            "duration_minutes": interview.duration_minutes,
            "location": interview.location,
            "meeting_link": interview.meeting_link,
            "use_room": interview.use_room,
            "note": interview.note,
            "status": interview.status.value,
            "job_application_id": interview.job_application_id,
            "created_by_id": interview.created_by_id,
            "reminder_sent_at": interview.reminder_sent_at,
        }


class InterviewSessionMapper:
    @staticmethod
    def to_domain(raw: InterviewSessionModel) -> InterviewSession:
        return InterviewSession(
            id=raw.id,
            interview_id=raw.interview_id,
            started_at=raw.started_at,
            ended_at=raw.ended_at,
            started_by_id=raw.started_by_id,
            monitoring_consent_at=raw.monitoring_consent_at,
            monitoring_notice_version=raw.monitoring_notice_version,
            created_at=raw.created_at,
        )

    @staticmethod
    def to_persistence(session: InterviewSession) -> dict[str, Any]:
        return {
            "id": session.id,
            "interview_id": session.interview_id,
            "started_at": session.started_at,
            "ended_at": session.ended_at,
            "started_by_id": session.started_by_id,
            "monitoring_consent_at": session.monitoring_consent_at,
            "monitoring_notice_version": session.monitoring_notice_version,
        }
