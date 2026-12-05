"""CV-module domain exceptions: module-specific codes on top of the shared categories."""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class CvNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("CV", id, "CV_NOT_FOUND")


class CvAlreadyPublishedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("CV is already published", "CV_ALREADY_PUBLISHED")


class CvAlreadyDraftException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("CV is already in draft", "CV_ALREADY_DRAFT")


class CvAlreadyDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("CV is already deleted", "CV_ALREADY_DELETED")


class CvNotDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("CV is not deleted", "CV_NOT_DELETED")


class CvOwnershipException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not the owner of this CV", "CV_NOT_OWNER")


class CvDownloadAccessDeniedException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You do not have access to download this CV", "CV_DOWNLOAD_ACCESS_DENIED")


class CvTitleRequiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("CV title cannot be empty", "CV_TITLE_REQUIRED")


class CvFileRequiredException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("A CV file is required", "CV_FILE_REQUIRED")


class CvInvalidFileTypeException(BusinessRuleViolationException):
    def __init__(self, mime_type: str) -> None:
        super().__init__(
            f'Unsupported CV file type "{mime_type}". Only PDF, DOC, and DOCX are allowed',
            "CV_INVALID_FILE_TYPE",
        )


class CvFileTooLargeException(BusinessRuleViolationException):
    def __init__(self, size_bytes: int, max_size_bytes: int) -> None:
        super().__init__(
            f"CV file ({size_bytes} bytes) exceeds the maximum allowed size "
            f"({max_size_bytes} bytes)",
            "CV_FILE_TOO_LARGE",
        )


class CvReferencedByActiveApplicationException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This CV is referenced by an active job application and cannot be deleted",
            "CV_REFERENCED_BY_ACTIVE_APPLICATION",
        )
