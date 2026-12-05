from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.work_mode import WorkMode


@dataclass(kw_only=True)
class SavedSearch(BaseEntity):
    """A candidate's saved job search; every filter is optional. The table has no
    updatedAt; the inherited field is unused."""

    user_id: str
    keyword: str | None = None
    location: str | None = None
    category_id: str | None = None
    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
