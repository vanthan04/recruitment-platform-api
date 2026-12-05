"""Job-application request DTOs.

Body checks list the class-validator decorators of the NestJS DTOs bottom-up,
so a failed request reports the same messages in the same order (see
``common/validators/rules.py``).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import (
    check,
    enum_message,
    is_boolean,
    is_in,
    is_not_empty,
    is_string,
    is_uuid,
    max_length,
    optional,
)
from app.modules.application.application.commands.apply_job_command import ApplyJobInput
from app.modules.application.domain.repositories.application_annotation_repository import (
    APPLICATION_NOTE_MAX_LENGTH,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus


def _uuid_rules(field: str) -> list[tuple[Any, str]]:
    return [(is_not_empty, f"{field} should not be empty"), (is_uuid, f"{field} must be a UUID")]


def _optional_text(field: str, max_len: int) -> list[tuple[Any, str]]:
    return [
        (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters"),
        (is_string, f"{field} must be a string"),
    ]


class ApplyJobDto(RequestDto):
    job_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    cv_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    cover_letter: str | None = None

    @field_validator("job_id", mode="before")
    @classmethod
    def _job_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("jobId"))

    @field_validator("cv_id", mode="before")
    @classmethod
    def _cv_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("cvId"))

    @field_validator("cover_letter", mode="before")
    @classmethod
    def _cover_letter(cls, v: Any) -> Any:
        return optional(v, _optional_text("coverLetter", 2000))

    def to_input(self) -> ApplyJobInput:
        return ApplyJobInput(job_id=self.job_id, cv_id=self.cv_id, cover_letter=self.cover_letter)


_STATUS_VALUES = [s.value for s in ApplicationStatus]


class UpdateApplicationStatusDto(RequestDto):
    status: ApplicationStatus = Field(default=None, validate_default=True)  # type: ignore[assignment]
    note: str | None = None

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, v: Any) -> Any:
        return check(
            v,
            [
                (is_not_empty, "status should not be empty"),
                (is_in(_STATUS_VALUES), enum_message("status", _STATUS_VALUES)),
            ],
        )

    @field_validator("note", mode="before")
    @classmethod
    def _note(cls, v: Any) -> Any:
        return optional(v, _optional_text("note", 1000))


class AddApplicationNoteDto(RequestDto):
    content: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("content", mode="before")
    @classmethod
    def _content(cls, v: Any) -> Any:
        n = APPLICATION_NOTE_MAX_LENGTH
        return check(
            v,
            [
                (max_length(n), f"content must be shorter than or equal to {n} characters"),
                (is_not_empty, "content should not be empty"),
                (is_string, "content must be a string"),
            ],
        )


class SetApplicationStarredDto(RequestDto):
    starred: bool = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("starred", mode="before")
    @classmethod
    def _starred(cls, v: Any) -> Any:
        return check(v, [(is_boolean, "starred must be a boolean value")])
