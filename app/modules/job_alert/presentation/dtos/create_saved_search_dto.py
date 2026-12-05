"""Body of POST /saved-searches (class-validator rules listed bottom-up, see
``common/validators/rules.py``)."""

from __future__ import annotations

from typing import Any

from pydantic import field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import enum_message, is_in, is_string, optional
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.work_mode import WorkMode
from app.modules.job_alert.application.commands.create_saved_search_command import (
    CreateSavedSearchInput,
)


def _string(field: str, value: Any) -> Any:
    return optional(value, [(is_string, f"{field} must be a string")])


def _enum(field: str, enum_cls: type, value: Any) -> Any:
    values = [m.value for m in enum_cls]
    return optional(value, [(is_in(values), enum_message(field, values))])


class CreateSavedSearchDto(RequestDto):
    keyword: str | None = None
    location: str | None = None
    category_id: str | None = None
    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None

    @field_validator("keyword", mode="before")
    @classmethod
    def _keyword(cls, v: Any) -> Any:
        return _string("keyword", v)

    @field_validator("location", mode="before")
    @classmethod
    def _location(cls, v: Any) -> Any:
        return _string("location", v)

    @field_validator("category_id", mode="before")
    @classmethod
    def _category_id(cls, v: Any) -> Any:
        return _string("categoryId", v)

    @field_validator("employment_type", mode="before")
    @classmethod
    def _employment_type(cls, v: Any) -> Any:
        return _enum("employmentType", EmploymentType, v)

    @field_validator("work_mode", mode="before")
    @classmethod
    def _work_mode(cls, v: Any) -> Any:
        return _enum("workMode", WorkMode, v)

    def to_input(self) -> CreateSavedSearchInput:
        return CreateSavedSearchInput(
            keyword=self.keyword,
            location=self.location,
            category_id=self.category_id,
            employment_type=self.employment_type,
            work_mode=self.work_mode,
        )
