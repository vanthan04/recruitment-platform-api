"""Server-to-server authentication: a shared bearer token from the API."""

from __future__ import annotations

import hmac

from fastapi import Request

from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.presentation.error_handlers import ServiceError


def require_service_token(request: Request) -> None:
    settings: DetectionSettings = request.app.state.container.resolve(DetectionSettings)
    if settings.allow_anonymous:
        return

    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    expected = settings.service_token.get_secret_value() if settings.service_token else ""
    # Constant-time comparison; an empty expected token never matches.
    if (
        scheme.lower() != "bearer"
        or not expected
        or not hmac.compare_digest(token.encode(), expected.encode())
    ):
        raise ServiceError(401, "UNAUTHORIZED", "Missing or invalid service token")
