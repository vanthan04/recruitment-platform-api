"""Shared pieces of the model-output schemas (the counterparts of the zod schemas).

Each schema is the only shape a model's tool-call arguments are ever trusted
through: they are validated with ``model_validate`` — never parsed out of free
text — and a result that fails validation is rejected outright. Unknown keys are
dropped (zod's default ``strip``); values are not coerced across types (a string
is never read as a number), as zod does not.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, BeforeValidator, ConfigDict
from pydantic.alias_generators import to_camel


class OutputSchema(BaseModel):
    """camelCase on the wire (what the model sees in the tool's JSON schema and
    sends back), snake_case in Python."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, strict=True, extra="ignore"
    )


def _whole_number(value: Any) -> Any:
    # zod's `.int()`: any integral number (85 or 85.0), never a bool or a string.
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


WholeNumber = Annotated[int, BeforeValidator(_whole_number)]


def submission_tool(
    name: str, description: str, schema: type[BaseModel], ack: str
) -> StructuredTool:
    """A tool the model calls to hand over its answer. Bound to the model like any
    other tool, but never executed: its arguments are read from the response's
    ``tool_calls`` and validated against ``schema`` directly."""

    func: Callable[..., str] = lambda **_: ack  # noqa: E731
    # The JSON schema itself, not the model class: LangChain rebuilds a model
    # class's top-level fields under their Python names, so the model would be
    # told ``experience_years`` instead of the wire name ``experienceYears``.
    return StructuredTool.from_function(
        func=func,
        name=name,
        description=description,
        args_schema=schema.model_json_schema(by_alias=True),
    )
