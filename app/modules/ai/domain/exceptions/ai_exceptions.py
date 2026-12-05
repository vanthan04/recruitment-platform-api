"""``ai`` module exceptions.

The provider/output ones are ExternalServiceException (503): a failure here is
never the recruiter's fault, so it must not read as a 400. A raw provider
error message never reaches a client; it is logged and replaced by these
fixed messages (see ``infrastructure/providers/provider_error.py``).
"""

from __future__ import annotations

from app.common.exceptions.domain_exception import (
    EntityNotFoundException,
    ExternalServiceException,
)


class AiProviderException(ExternalServiceException):
    def __init__(self, message: str = "The AI provider request failed") -> None:
        super().__init__(message, "AI_PROVIDER_ERROR")


class AiTimeoutException(ExternalServiceException):
    def __init__(self, message: str = "The AI provider request timed out") -> None:
        super().__init__(message, "AI_PROVIDER_TIMEOUT")


class InvalidAiOutputException(ExternalServiceException):
    def __init__(self, message: str = "The AI provider returned an invalid result") -> None:
        super().__init__(message, "AI_INVALID_OUTPUT")


class AiToolExecutionException(ExternalServiceException):
    def __init__(self, tool_name: str) -> None:
        super().__init__(f'Tool "{tool_name}" failed to execute', "AI_TOOL_EXECUTION_ERROR")


class UnregisteredToolException(ExternalServiceException):
    def __init__(self, tool_name: str) -> None:
        super().__init__(
            f'The AI provider attempted to call an unregistered tool: "{tool_name}"',
            "AI_UNREGISTERED_TOOL",
        )


class CvAnalysisNotFoundException(EntityNotFoundException):
    def __init__(self, cv_id: str | None = None) -> None:
        super().__init__("CvAnalysis", cv_id, "CV_ANALYSIS_NOT_FOUND")
