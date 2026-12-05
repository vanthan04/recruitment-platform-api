"""CV request DTOs (checks listed bottom-up, as in ``common/validators/rules.py``)."""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.domain.unset import UNSET
from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import Rule, check, is_not_empty, is_string, max_length, optional
from app.modules.cv.application.commands.update_cv_command import UpdateCvInput


def _title_rules(*, required: bool) -> list[Rule]:
    rules: list[Rule] = [(max_length(300), "title must be shorter than or equal to 300 characters")]
    if required:
        rules.append((is_not_empty, "title should not be empty"))
    rules.append((is_string, "title must be a string"))
    return rules


class CreateCvDto(RequestDto):
    """The text fields of the ``POST /cvs`` multipart body; the file is a
    separate part (see ``cv_upload.py``)."""

    title: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: Any) -> Any:
        return check(v, _title_rules(required=True))


class UpdateCvDto(RequestDto):
    title: str | None = None

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: Any) -> Any:
        return optional(v, _title_rules(required=False))

    def to_input(self) -> UpdateCvInput:
        # A title that was not sent leaves it unchanged. A sent null passes
        # @IsOptional but still reaches updateTitle, which refuses it with
        # CV_TITLE_REQUIRED, as in NestJS.
        return UpdateCvInput(title=self.title if "title" in self.model_fields_set else UNSET)
