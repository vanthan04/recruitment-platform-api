from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import (
    Rule,
    check,
    is_not_empty,
    is_string,
    max_length,
    optional,
)


def _name_rules() -> list[Rule]:
    # @IsString @IsNotEmpty @MaxLength(100), reported bottom-up.
    return [
        (max_length(100), "name must be shorter than or equal to 100 characters"),
        (is_not_empty, "name should not be empty"),
        (is_string, "name must be a string"),
    ]


class CreateSkillDto(RequestDto):
    name: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: Any) -> Any:
        return check(v, _name_rules())


class UpdateSkillDto(RequestDto):
    """``PartialType(CreateSkillDto)``."""

    name: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: Any) -> Any:
        return optional(v, _name_rules())
