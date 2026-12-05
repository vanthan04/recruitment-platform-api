from __future__ import annotations

from dataclasses import dataclass

from app.modules.job.domain.exceptions.job_exceptions import InvalidSalaryRangeException


@dataclass(frozen=True)
class SalaryRange:
    """Immutable salary range with currency."""

    min: int | None
    max: int | None
    currency: str = "VND"

    def __post_init__(self) -> None:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise InvalidSalaryRangeException()

    @property
    def is_negotiable(self) -> bool:
        return self.min is None and self.max is None

    def format(self) -> str:
        if self.is_negotiable:
            return "Negotiable"
        if self.min and self.max:
            return f"{self.min:,} - {self.max:,} {self.currency}"
        if self.min:
            return f"From {self.min:,} {self.currency}"
        if self.max:
            return f"Up to {self.max:,} {self.currency}"
        return "Negotiable"
