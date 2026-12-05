from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class SavedSearchCategoryNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Category", id, "JOB_ALERT_CATEGORY_NOT_FOUND")


class SavedSearchNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("SavedSearch", id, "JOB_ALERT_SAVED_SEARCH_NOT_FOUND")


class SavedSearchOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this saved search", "JOB_ALERT_NOT_OWNER")


class TooManySavedSearchesException(BusinessRuleViolationException):
    def __init__(self, limit: int) -> None:
        super().__init__(
            f"You can save up to {limit} searches \u2014 delete one before creating another",
            "JOB_ALERT_SAVED_SEARCH_LIMIT_REACHED",
        )
