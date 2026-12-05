from __future__ import annotations

from typing import Any

from pydantic import Field, ValidationError, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import (
    ConstraintError,
    Rule,
    check,
    is_array,
    is_in,
    is_not_empty,
    is_string,
    max_length,
    optional,
    validation_messages,
)
from app.modules.ai.agents.screening_agent import ScreeningTurn
from app.modules.ai.application.queries.get_job_recommendations_query import (
    MAX_RECOMMENDATIONS,
)

MAX_PRIOR_TURNS = 20


def _required_text(field: str, max_len: int) -> list[Rule]:
    """``@IsString() @IsNotEmpty() @MaxLength(n)`` (reported bottom-up)."""
    return [
        (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters"),
        (is_not_empty, f"{field} should not be empty"),
        (is_string, f"{field} must be a string"),
    ]


def _text(field: str, max_len: int) -> list[Rule]:
    """``@IsString() @MaxLength(n)``."""
    return [
        (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters"),
        (is_string, f"{field} must be a string"),
    ]


class ScreeningTurnDto(RequestDto):
    role: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    content: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("role", mode="before")
    @classmethod
    def _role(cls, v: Any) -> Any:
        return check(
            v,
            [
                (
                    is_in(["user", "assistant"]),
                    "role must be one of the following values: user, assistant",
                )
            ],
        )

    @field_validator("content", mode="before")
    @classmethod
    def _content(cls, v: Any) -> Any:
        return check(v, _text("content", 4000))

    def to_turn(self) -> ScreeningTurn:
        return ScreeningTurn(
            role="user" if self.role == "user" else "assistant", content=self.content
        )


def _prior_messages(value: Any) -> Any:
    """``@IsOptional @IsArray @ArrayMaxSize(20) @ValidateNested({ each: true })``."""
    if value is None:
        return None
    own = [
        message
        for predicate, message in (
            (
                lambda x: isinstance(x, list) and len(x) <= MAX_PRIOR_TURNS,
                f"priorMessages must contain no more than {MAX_PRIOR_TURNS} elements",
            ),
            (is_array, "priorMessages must be an array"),
        )
        if not predicate(value)
    ]
    nested: list[str] = []
    parsed: list[ScreeningTurnDto] = []
    for index, item in enumerate(value if isinstance(value, list) else []):
        if not isinstance(item, dict):
            nested.append(
                f"priorMessages.{index}.nested property priorMessages "
                "must be either object or array"
            )
            continue
        try:
            parsed.append(ScreeningTurnDto.model_validate(item))
        except ValidationError as error:
            nested.extend(f"priorMessages.{index}.{m}" for m in validation_messages(error))
    if own or nested:
        raise ConstraintError(own + nested)
    return parsed


class AskScreeningQuestionDto(RequestDto):
    question: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    prior_messages: list[ScreeningTurnDto] | None = None
    """Earlier turns of this conversation, oldest first — the client resends the
    history on every call; nothing is stored server-side."""

    @field_validator("question", mode="before")
    @classmethod
    def _question(cls, v: Any) -> Any:
        return check(v, _required_text("question", 1000))

    @field_validator("prior_messages", mode="before")
    @classmethod
    def _prior(cls, v: Any) -> Any:
        return _prior_messages(v)

    def prior_turns(self) -> list[ScreeningTurn]:
        return [turn.to_turn() for turn in self.prior_messages or []]


class SuggestJobSkillsDto(RequestDto):
    title: str | None = None
    description: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: Any) -> Any:
        return optional(v, _text("title", 150))

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: Any) -> Any:
        return check(v, _required_text("description", 5000))


class DraftJobDto(RequestDto):
    hints: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("hints", mode="before")
    @classmethod
    def _hints(cls, v: Any) -> Any:
        return check(v, _required_text("hints", 2000))


class JobRecommendationsQueryDto(RequestDto):
    limit: int = Field(10, ge=1, le=MAX_RECOMMENDATIONS)
