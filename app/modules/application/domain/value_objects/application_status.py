from __future__ import annotations

from enum import StrEnum


class ApplicationStatus(StrEnum):
    APPLIED = "APPLIED"
    SCREENING = "SCREENING"
    SHORTLISTED = "SHORTLISTED"
    INTERVIEW = "INTERVIEW"
    OFFER = "OFFER"
    HIRED = "HIRED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


# Recruiter-driven forward pipeline. REJECTED is reachable from any
# non-terminal step (a candidate can be rejected at any stage); WITHDRAWN is
# candidate-driven and handled separately (see JobApplication.withdraw), not
# part of this recruiter-facing transition map.
_FORWARD_TRANSITIONS: dict[ApplicationStatus, tuple[ApplicationStatus, ...]] = {
    ApplicationStatus.APPLIED: (ApplicationStatus.SCREENING, ApplicationStatus.REJECTED),
    ApplicationStatus.SCREENING: (ApplicationStatus.SHORTLISTED, ApplicationStatus.REJECTED),
    ApplicationStatus.SHORTLISTED: (ApplicationStatus.INTERVIEW, ApplicationStatus.REJECTED),
    ApplicationStatus.INTERVIEW: (ApplicationStatus.OFFER, ApplicationStatus.REJECTED),
    ApplicationStatus.OFFER: (ApplicationStatus.HIRED, ApplicationStatus.REJECTED),
    ApplicationStatus.HIRED: (),
    ApplicationStatus.REJECTED: (),
    ApplicationStatus.WITHDRAWN: (),
}


def is_terminal_application_status(status: ApplicationStatus) -> bool:
    return not _FORWARD_TRANSITIONS[status]


def can_transition_application_status(
    from_status: ApplicationStatus, to_status: ApplicationStatus
) -> bool:
    return to_status in _FORWARD_TRANSITIONS[from_status]
