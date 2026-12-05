"""Job request DTOs.

Body checks list the class-validator decorators of the NestJS DTOs bottom-up,
so a failed request reports the same messages in the same order (see
``common/validators/rules.py``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from app.common.domain.unset import UNSET
from app.common.dtos.base_dto import RequestDto
from app.common.dtos.page_options import PageOptionsDto
from app.common.validators.rules import (
    Rule,
    check,
    each_string,
    enum_message,
    is_array,
    is_in,
    is_int,
    is_iso_date,
    is_not_empty,
    is_string,
    is_uuid,
    max_length,
    min_value,
    optional,
    parse_iso_datetime,
)
from app.modules.job.application.commands.create_job_command import CreateJobInput
from app.modules.job.application.commands.update_job_command import UpdateJobInput
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_level import JobLevel
from app.modules.job.domain.value_objects.job_sort_option import JobSortOption
from app.modules.job.domain.value_objects.job_status import JobStatus
from app.modules.job.domain.value_objects.work_mode import WorkMode


def _required() -> Any:
    return Field(default=None, validate_default=True)


def _required_text(field: str, max_len: int | None = None) -> list[Rule]:
    rules: list[Rule] = []
    if max_len is not None:
        rules.append(
            (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters")
        )
    rules += [
        (is_not_empty, f"{field} should not be empty"),
        (is_string, f"{field} must be a string"),
    ]
    return rules


def _enum(field: str, enum_cls: type) -> list[Rule]:
    values = [m.value for m in enum_cls]
    return [(is_in(values), enum_message(field, values))]


def _non_negative_int(field: str) -> list[Rule]:
    return [
        (min_value(0), f"{field} must not be less than 0"),
        (is_int, f"{field} must be an integer number"),
    ]


def _string_array(field: str) -> list[Rule]:
    return [
        (each_string, f"each value in {field} must be a string"),
        (is_array, f"{field} must be an array"),
    ]


class _JobBodyDto(RequestDto):
    """Shared field checks of CreateJobDto / UpdateJobDto (``PartialType``)."""

    title: str | None = None
    description: str | None = None
    location: str | None = None
    address: str | None = None
    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
    level: JobLevel | None = None
    category_id: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str | None = None
    requirements: list[str] | None = None
    benefits: list[str] | None = None
    working_hours: list[str] | None = None
    expires_at: datetime | None = None
    skill_ids: list[str] | None = None

    @field_validator("address", mode="before")
    @classmethod
    def _address(cls, v: Any) -> Any:
        return optional(
            v,
            [
                (max_length(300), "address must be shorter than or equal to 300 characters"),
                (is_string, "address must be a string"),
            ],
        )

    @field_validator("employment_type", mode="before")
    @classmethod
    def _employment_type(cls, v: Any) -> Any:
        return optional(v, _enum("employmentType", EmploymentType))

    @field_validator("work_mode", mode="before")
    @classmethod
    def _work_mode(cls, v: Any) -> Any:
        return optional(v, _enum("workMode", WorkMode))

    @field_validator("level", mode="before")
    @classmethod
    def _level(cls, v: Any) -> Any:
        return optional(v, _enum("level", JobLevel))

    @field_validator("category_id", mode="before")
    @classmethod
    def _category_id(cls, v: Any) -> Any:
        return optional(v, [(is_uuid, "categoryId must be a UUID")])

    @field_validator("salary_min", mode="before")
    @classmethod
    def _salary_min(cls, v: Any) -> Any:
        return optional(v, _non_negative_int("salaryMin"))

    @field_validator("salary_max", mode="before")
    @classmethod
    def _salary_max(cls, v: Any) -> Any:
        return optional(v, _non_negative_int("salaryMax"))

    @field_validator("currency", mode="before")
    @classmethod
    def _currency(cls, v: Any) -> Any:
        return optional(v, [(is_string, "currency must be a string")])

    @field_validator("requirements", mode="before")
    @classmethod
    def _requirements(cls, v: Any) -> Any:
        return optional(v, _string_array("requirements"))

    @field_validator("benefits", mode="before")
    @classmethod
    def _benefits(cls, v: Any) -> Any:
        return optional(v, _string_array("benefits"))

    @field_validator("working_hours", mode="before")
    @classmethod
    def _working_hours(cls, v: Any) -> Any:
        return optional(v, _string_array("workingHours"))

    @field_validator("expires_at", mode="before")
    @classmethod
    def _expires_at(cls, v: Any) -> Any:
        optional(v, [(is_iso_date, "expiresAt must be a valid ISO 8601 date string")])
        return parse_iso_datetime(v) if v is not None else None

    @field_validator("skill_ids", mode="before")
    @classmethod
    def _skill_ids(cls, v: Any) -> Any:
        return optional(v, _string_array("skillIds"))


class CreateJobDto(_JobBodyDto):
    title: str = _required()
    description: str = _required()
    location: str = _required()
    # Create-time defaults (shown in the API docs; the handler applies the same ones).
    employment_type: EmploymentType | None = EmploymentType.FULL_TIME
    work_mode: WorkMode | None = WorkMode.ONSITE
    currency: str | None = "VND"

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: Any) -> Any:
        return check(v, _required_text("title", 200))

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: Any) -> Any:
        return check(v, _required_text("description"))

    @field_validator("location", mode="before")
    @classmethod
    def _location(cls, v: Any) -> Any:
        return check(v, _required_text("location", 200))

    def to_input(self) -> CreateJobInput:
        return CreateJobInput(
            title=self.title,
            description=self.description,
            location=self.location,
            address=self.address,
            employment_type=self.employment_type,
            work_mode=self.work_mode,
            level=self.level,
            category_id=self.category_id,
            salary_min=self.salary_min,
            salary_max=self.salary_max,
            currency=self.currency,
            requirements=self.requirements,
            benefits=self.benefits,
            working_hours=self.working_hours,
            expires_at=self.expires_at,
            skill_ids=self.skill_ids or [],
        )


class UpdateJobDto(_JobBodyDto):
    """Every field optional, and (unlike NestJS ``PartialType``) without create defaults."""

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: Any) -> Any:
        return optional(v, _required_text("title", 200))

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: Any) -> Any:
        return optional(v, _required_text("description"))

    @field_validator("location", mode="before")
    @classmethod
    def _location(cls, v: Any) -> Any:
        return optional(v, _required_text("location", 200))

    def to_input(self) -> UpdateJobInput:
        """Only the properties the client sent; the rest stay ``UNSET``."""
        sent = {name: getattr(self, name) for name in self.model_fields_set}
        return UpdateJobInput(**{name: sent.get(name, UNSET) for name in _UPDATE_FIELDS})


_UPDATE_FIELDS = tuple(UpdateJobDto.model_fields)


class SearchJobDto(PageOptionsDto):
    keyword: str | None = None
    location: str | None = None
    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
    salary_min: int | None = Field(None, ge=0)
    salary_max: int | None = Field(None, ge=0)
    company_id: str | None = None
    category_id: str | None = None
    level: JobLevel | None = None
    sort: JobSortOption | None = None
    # Comma-separated (?skillIds=a,b) or repeated (?skillIds=a&skillIds=b).
    skill_ids: list[str] | None = None

    @field_validator("skill_ids", mode="before")
    @classmethod
    def _split_skill_ids(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = [v]
        if isinstance(v, list) and len(v) == 1 and isinstance(v[0], str):
            return [s for s in v[0].split(",") if s]
        return v


class ListMyJobsDto(PageOptionsDto):
    status: JobStatus | None = None
