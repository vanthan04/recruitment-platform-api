"""Detection failures. Each carries the stable ``code`` callers branch on; the
presentation layer maps the class to an HTTP status."""

from __future__ import annotations


class DetectionException(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class InvalidMediaException(DetectionException):
    """-> 400: empty, undecodable or unreadable media."""


class MediaTooLargeException(DetectionException):
    """-> 413: too many bytes or pixels."""


class UnsupportedMediaTypeException(DetectionException):
    """-> 415"""


class ModelUnavailableException(DetectionException):
    """-> 503: the model failed to load."""

    def __init__(self) -> None:
        super().__init__("MODEL_UNAVAILABLE", "The detection model is not loaded")


class DetectorBusyException(DetectionException):
    """-> 503: too many inferences in flight; the caller drops this frame."""

    def __init__(self) -> None:
        super().__init__("AI_BUSY", "Too many inference requests in progress, try again shortly")
