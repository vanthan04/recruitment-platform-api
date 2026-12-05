from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class JobCompanyDto(ResponseModel):
    id: str
    name: str
    logo_url: str | None


class JobCategoryDto(ResponseModel):
    id: str
    name: str
    slug: str


class JobSkillDto(ResponseModel):
    id: str
    name: str
    slug: str


class JobResponseDto(ResponseModel):
    """Field order is the JSON key order the NestJS API produced."""

    id: str
    title: str
    description: str
    company_id: str
    company: JobCompanyDto | None
    category_id: str | None
    category: JobCategoryDto | None
    location: str
    address: str | None
    employment_type: str
    work_mode: str
    level: str | None
    status: str
    view_count: int
    salary_min: int | None
    salary_max: int | None
    currency: str
    requirements: list[str]
    benefits: list[str]
    working_hours: list[str]
    expires_at: datetime | None
    posted_by_id: str
    skills: list[JobSkillDto]
    created_at: datetime
    updated_at: datetime
