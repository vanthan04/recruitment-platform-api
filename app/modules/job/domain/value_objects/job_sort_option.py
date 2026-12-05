from enum import StrEnum


class JobSortOption(StrEnum):
    """Job list sort option: a query concern, kept with the other job value objects."""

    NEWEST = "newest"
    SALARY_DESC = "salary_desc"
    VIEWS_DESC = "views_desc"
