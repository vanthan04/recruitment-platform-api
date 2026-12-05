from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
)


class CategoryNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Category", id, "CATEGORY_NOT_FOUND")


class CategoryInUseException(BusinessRuleViolationException):
    def __init__(self, job_count: int) -> None:
        super().__init__(
            f"Cannot delete this category — it is still used by {job_count} job(s)",
            "CATEGORY_IN_USE",
        )
