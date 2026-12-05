from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
)


class SkillNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Skill", id, "SKILL_NOT_FOUND")


class SkillInUseException(BusinessRuleViolationException):
    def __init__(self, job_count: int) -> None:
        super().__init__(
            f"Cannot delete this skill — it is still used by {job_count} job(s)",
            "SKILL_IN_USE",
        )
