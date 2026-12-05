"""Company request DTOs.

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
    is_in,
    is_not_empty,
    is_string,
    is_url,
    max_length,
    optional,
)
from app.modules.company.application.commands.create_company_command import CreateCompanyInput
from app.modules.company.application.commands.update_company_command import UpdateCompanyInput
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType


def _name_rules() -> list[Rule]:
    return [
        (max_length(200), "name must be shorter than or equal to 200 characters"),
        (is_not_empty, "name should not be empty"),
        (is_string, "name must be a string"),
    ]


def _text(field: str, max_len: int | None = None) -> list[Rule]:
    rules: list[Rule] = []
    if max_len is not None:
        rules.append(
            (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters")
        )
    rules.append((is_string, f"{field} must be a string"))
    return rules


def _enum(field: str, enum_cls: type) -> list[Rule]:
    values = [m.value for m in enum_cls]
    return [(is_in(values), enum_message(field, values))]


class _CompanyBodyDto(RequestDto):
    """Shared field checks of CreateCompanyDto / UpdateCompanyDto (``PartialType``)."""

    name: str | None = None
    logo_url: str | None = None
    description: str | None = None
    website: str | None = None
    size: CompanySize | None = None
    company_type: CompanyType | None = None
    address: str | None = None
    province: str | None = None
    ward: str | None = None

    @field_validator("logo_url", mode="before")
    @classmethod
    def _logo_url(cls, v: Any) -> Any:
        return optional(v, [(is_url, "logoUrl must be a URL address")])

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: Any) -> Any:
        return optional(v, _text("description"))

    @field_validator("website", mode="before")
    @classmethod
    def _website(cls, v: Any) -> Any:
        return optional(v, [(is_url, "website must be a URL address")])

    @field_validator("size", mode="before")
    @classmethod
    def _size(cls, v: Any) -> Any:
        return optional(v, _enum("size", CompanySize))

    @field_validator("company_type", mode="before")
    @classmethod
    def _company_type(cls, v: Any) -> Any:
        return optional(v, _enum("companyType", CompanyType))

    @field_validator("address", mode="before")
    @classmethod
    def _address(cls, v: Any) -> Any:
        return optional(v, _text("address", 300))

    @field_validator("province", mode="before")
    @classmethod
    def _province(cls, v: Any) -> Any:
        return optional(v, _text("province", 200))

    @field_validator("ward", mode="before")
    @classmethod
    def _ward(cls, v: Any) -> Any:
        return optional(v, _text("ward", 200))


class CreateCompanyDto(_CompanyBodyDto):
    name: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: Any) -> Any:
        return check(v, _name_rules())

    def to_input(self) -> CreateCompanyInput:
        return CreateCompanyInput(
            name=self.name,
            logo_url=self.logo_url,
            description=self.description,
            website=self.website,
            size=self.size,
            company_type=self.company_type,
            address=self.address,
            province=self.province,
            ward=self.ward,
        )


class UpdateCompanyDto(_CompanyBodyDto):
    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, v: Any) -> Any:
        return optional(v, _name_rules())

    def to_input(self) -> UpdateCompanyInput:
        """Only the properties the client sent; the rest stay ``UNSET``."""
        sent = {name: getattr(self, name) for name in self.model_fields_set}
        return UpdateCompanyInput(**{name: sent.get(name, UNSET) for name in _UPDATE_FIELDS})


_UPDATE_FIELDS = tuple(UpdateCompanyDto.model_fields)


class SearchCompanyDto(PageOptionsDto):
    keyword: str | None = None
