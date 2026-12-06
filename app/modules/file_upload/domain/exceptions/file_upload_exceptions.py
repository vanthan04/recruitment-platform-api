from __future__ import annotations

from app.common.exceptions.domain_exception import BusinessRuleViolationException


class FileMissingException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("No file was provided", "FILE_UPLOAD_MISSING_FILE")


class InvalidFileTypeException(BusinessRuleViolationException):
    def __init__(self, mime_type: str) -> None:
        super().__init__(f'File type "{mime_type}" is not allowed', "FILE_UPLOAD_INVALID_TYPE")
