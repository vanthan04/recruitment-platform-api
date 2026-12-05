from enum import StrEnum


class WorkMode(StrEnum):
    """Separate from EmploymentType so a job can be, e.g., FULL_TIME + REMOTE."""

    ONSITE = "ONSITE"
    HYBRID = "HYBRID"
    REMOTE = "REMOTE"
