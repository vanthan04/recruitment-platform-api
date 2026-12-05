from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity
from app.modules.application.domain.exceptions.application_exceptions import (
    InvalidApplicationStatusTransitionException,
)
from app.modules.application.domain.value_objects.application_status import (
    ApplicationStatus,
    can_transition_application_status,
    is_terminal_application_status,
)


@dataclass(kw_only=True)
class JobApplication(BaseEntity):
    user_id: str
    job_id: str
    # None once the CV that was applied with has been purged: the application
    # record itself is preserved.
    cv_id: str | None = None
    cover_letter: str | None = None
    status: ApplicationStatus = ApplicationStatus.APPLIED

    def transition_to(self, new_status: ApplicationStatus) -> None:
        """Recruiter-driven forward transition (APPLIED -> ... -> HIRED, or
        REJECTED from any non-terminal step)."""
        if not can_transition_application_status(self.status, new_status):
            raise InvalidApplicationStatusTransitionException(self.status, new_status)
        self.status = new_status

    def withdraw(self) -> None:
        """Candidate-driven: withdraw from any non-terminal state."""
        if is_terminal_application_status(self.status):
            raise InvalidApplicationStatusTransitionException(
                self.status, ApplicationStatus.WITHDRAWN
            )
        self.status = ApplicationStatus.WITHDRAWN
