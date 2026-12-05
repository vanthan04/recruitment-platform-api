"""Authenticates a Socket.IO handshake from the httpOnly ``access_token`` cookie.

The REST API reads the same token from the Bearer header; a browser can't set
that header for a socket (and can't read the httpOnly cookie to do it), so the
gateways read the cookie straight off the handshake. Shared by every gateway.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.common.security.jwt_service import JwtService
from app.common.utils.cookie import parse_cookie

ACCESS_TOKEN_COOKIE = "access_token"


@dataclass(frozen=True)
class WsAuthPayload:
    id: str
    email: str
    role: str


class WsAuthenticationError(Exception):
    pass


def authenticate_socket(
    jwt_service: JwtService, secret: str, cookie_header: str | None
) -> WsAuthPayload:
    token = parse_cookie(cookie_header, ACCESS_TOKEN_COOKIE)
    if not token:
        raise WsAuthenticationError("Missing access_token cookie")
    try:
        payload = jwt_service.verify(token, secret=secret)
    except Exception as error:
        raise WsAuthenticationError(str(error)) from None
    return WsAuthPayload(id=payload.sub, email=payload.email, role=payload.role)
