"""Interview request DTOs (REST and WebSocket).

Body checks list the class-validator decorators of the NestJS DTOs bottom-up,
so a failed request reports the same messages in the same order (see
``common/validators/rules.py``).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.domain.unset import UNSET
from app.common.dtos.base_dto import RequestDto
from app.common.dtos.page_options import PageOptionsDto
from app.common.validators.rules import (
    Rule,
    check,
    enum_message,
    is_boolean,
    is_in,
    is_int,
    is_iso_date,
    is_not_empty,
    is_string,
    is_uuid,
    max_length,
    min_value,
    optional,
)
from app.modules.interview.application.commands.reschedule_interview_command import (
    RescheduleInterviewInput,
)
from app.modules.interview.application.commands.schedule_interview_command import (
    ScheduleInterviewInput,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus


def _text(field: str, max_len: int) -> list[Rule]:
    """``@IsString() @IsOptional() @MaxLength(n)``."""
    return [
        (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters"),
        (is_string, f"{field} must be a string"),
    ]


_DATE = "must be a valid ISO 8601 date string"

_USE_ROOM: list[Rule] = [(is_boolean, "useRoom must be a boolean value")]
_DURATION: list[Rule] = [
    (min_value(1), "durationMinutes must not be less than 1"),
    (is_int, "durationMinutes must be an integer number"),
]


class _InterviewDetailsDto(RequestDto):
    """The validators shared by schedule/reschedule. The fields are declared in
    each subclass, in the Nest DTO's property order (that order is the order of
    the reported messages)."""

    @field_validator("location", mode="before", check_fields=False)
    @classmethod
    def _location(cls, v: Any) -> Any:
        return optional(v, _text("location", 500))

    @field_validator("meeting_link", mode="before", check_fields=False)
    @classmethod
    def _meeting_link(cls, v: Any) -> Any:
        return optional(v, _text("meetingLink", 500))

    @field_validator("use_room", mode="before", check_fields=False)
    @classmethod
    def _use_room(cls, v: Any) -> Any:
        return optional(v, _USE_ROOM)

    @field_validator("note", mode="before", check_fields=False)
    @classmethod
    def _note(cls, v: Any) -> Any:
        return optional(v, _text("note", 1000))

    @field_validator("duration_minutes", mode="before", check_fields=False)
    @classmethod
    def _duration(cls, v: Any) -> Any:
        return optional(v, _DURATION)


class ScheduleInterviewDto(_InterviewDetailsDto):
    job_application_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    scheduled_at: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    location: str | None = None
    meeting_link: str | None = None
    use_room: bool | None = None
    note: str | None = None
    duration_minutes: int | None = None

    @field_validator("job_application_id", mode="before")
    @classmethod
    def _job_application_id(cls, v: Any) -> Any:
        return check(
            v,
            [
                (is_not_empty, "jobApplicationId should not be empty"),
                (is_uuid, "jobApplicationId must be a UUID"),
            ],
        )

    @field_validator("scheduled_at", mode="before")
    @classmethod
    def _scheduled_at(cls, v: Any) -> Any:
        return check(
            v,
            [
                (is_not_empty, "scheduledAt should not be empty"),
                (is_iso_date, f"scheduledAt {_DATE}"),
            ],
        )

    def to_input(self) -> ScheduleInterviewInput:
        return ScheduleInterviewInput(
            job_application_id=self.job_application_id,
            scheduled_at=self.scheduled_at,
            location=self.location,
            meeting_link=self.meeting_link,
            use_room=self.use_room,
            note=self.note,
            duration_minutes=int(self.duration_minutes)
            if self.duration_minutes is not None
            else None,
        )


class RescheduleInterviewDto(_InterviewDetailsDto):
    scheduled_at: str | None = None
    location: str | None = None
    meeting_link: str | None = None
    use_room: bool | None = None
    note: str | None = None
    duration_minutes: int | None = None

    @field_validator("scheduled_at", mode="before")
    @classmethod
    def _scheduled_at(cls, v: Any) -> Any:
        return optional(v, [(is_iso_date, f"scheduledAt {_DATE}")])

    def to_input(self) -> RescheduleInterviewInput:
        """Only the properties the client sent; the rest stay ``UNSET``."""
        sent = {name: getattr(self, name) for name in self.model_fields_set}
        return RescheduleInterviewInput(
            **{name: sent.get(name, UNSET) for name in _RESCHEDULE_FIELDS}
        )


_RESCHEDULE_FIELDS = tuple(RescheduleInterviewDto.model_fields)


def _query_bool(value: Any) -> Any:
    """``@Transform('true' -> true, 'false' -> false)`` then ``@IsBoolean()``."""
    return True if value == "true" else False if value == "false" else value


_STATUSES = [s.value for s in InterviewStatus]


class ListInterviewsDto(PageOptionsDto):
    status: InterviewStatus | None = None
    upcoming: bool | None = None
    """Only pending (SCHEDULED/RESCHEDULED) interviews that have not started yet, soonest first."""
    in_progress: bool | None = None
    """Only interviews with a session currently open (in progress)."""

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, v: Any) -> Any:
        return optional(v, [(is_in(_STATUSES), enum_message("status", _STATUSES))])

    @field_validator("upcoming", mode="before")
    @classmethod
    def _upcoming(cls, v: Any) -> Any:
        return optional(_query_bool(v), [(is_boolean, "upcoming must be a boolean value")])

    @field_validator("in_progress", mode="before")
    @classmethod
    def _in_progress(cls, v: Any) -> Any:
        return optional(_query_bool(v), [(is_boolean, "inProgress must be a boolean value")])


# ─── WebSocket payloads ─────────────────────────────────────


class RoomJoinWsDto(RequestDto):
    interview_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("interview_id", mode="before")
    @classmethod
    def _interview_id(cls, v: Any) -> Any:
        return check(v, [(is_uuid, "interviewId must be a UUID")])
