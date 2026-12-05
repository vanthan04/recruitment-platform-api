"""Company-module domain exceptions: module-specific codes on top of the shared categories."""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    DuplicateEntityException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class CompanyNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Company", id, "COMPANY_NOT_FOUND")


class CompanyAlreadyExistsException(DuplicateEntityException):
    def __init__(self) -> None:
        super().__init__("Company", "owner", "COMPANY_ALREADY_EXISTS")


class CompanySlugTakenException(DuplicateEntityException):
    """A slug collision (two recruiters racing on a similar company name), not
    "you already own a company"."""

    def __init__(self) -> None:
        super().__init__("Company", "name", "COMPANY_SLUG_TAKEN")


class CompanyOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this company", "COMPANY_NOT_OWNER")


class CompanyAlreadyDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Company is already deleted", "COMPANY_ALREADY_DELETED")


class InvalidLogoUrlException(BusinessRuleViolationException):
    """logoUrl must be a URL this app's own storage issued (POST /files/upload), so
    a profile can't embed a tracking pixel or hotlink an external image. ``website``
    is deliberately unrestricted."""

    def __init__(self) -> None:
        super().__init__(
            "logoUrl must point to a file uploaded through this app", "COMPANY_INVALID_LOGO_URL"
        )
