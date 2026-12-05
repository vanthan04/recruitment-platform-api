"""Base classes for request/response DTOs.

Wire format stays camelCase (what the frontend already sends/reads) while
Python code uses snake_case. Request DTOs forbid unknown properties, the
counterpart of the global ``ValidationPipe({ whitelist, forbidNonWhitelisted })``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class RequestDto(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        str_strip_whitespace=False,
    )


class ResponseModel(BaseModel):
    """Response DTOs: build with every field passed explicitly — fields never set
    are omitted from the JSON (the NestJS "undefined" behavior), ``None`` is ``null``."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
