"""HTTP-level exceptions raised by guards/controllers (NestJS ``HttpException`` family).

Kept separate from domain exceptions on purpose: the domain layer never
imports this module.
"""

from __future__ import annotations


class HttpException(Exception):
    def __init__(self, status_code: int, message: str | list[str]) -> None:
        super().__init__(message if isinstance(message, str) else ", ".join(message))
        self.status_code = status_code
        self.message = message


class UnauthorizedException(HttpException):
    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(401, message)


class ForbiddenException(HttpException):
    def __init__(self, message: str = "Forbidden resource") -> None:
        super().__init__(403, message)


class ServiceUnavailableException(HttpException):
    def __init__(self, message: str = "Service Unavailable") -> None:
        super().__init__(503, message)


class TooManyRequestsException(HttpException):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(429, "ThrottlerException: Too Many Requests")
        self.retry_after_seconds = retry_after_seconds
