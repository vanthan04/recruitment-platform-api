"""HS256 JWT signing/verification (replaces @nestjs/jwt).

Tokens carry exactly the claims the NestJS API signed — ``{sub, email, role}``
(+ ``jti`` on refresh tokens) plus ``iat``/``exp`` — so tokens issued by
either backend are accepted by the other while both run.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import jwt

from app.common.utils.duration import parse_duration_seconds

ALGORITHM = "HS256"


@dataclass(frozen=True)
class JwtPayload:
    sub: str
    email: str
    role: str
    jti: str | None = None
    iat: int | None = None
    exp: int | None = None


class InvalidTokenError(Exception):
    pass


class JwtService:
    def sign(self, claims: dict[str, Any], *, secret: str, expires_in: str | int) -> str:
        now = int(time.time())
        payload = {**claims, "iat": now, "exp": now + parse_duration_seconds(expires_in)}
        return jwt.encode(payload, secret, algorithm=ALGORITHM)

    def verify(self, token: str, *, secret: str) -> JwtPayload:
        try:
            data = jwt.decode(
                token,
                secret,
                algorithms=[ALGORITHM],
                options={"require": ["exp"], "verify_aud": False},
            )
        except jwt.PyJWTError as exc:
            raise InvalidTokenError(str(exc)) from exc
        return _to_payload(data)

    def decode(self, token: str) -> JwtPayload:
        """No signature check — only for reading back a token this process just signed."""
        return _to_payload(jwt.decode(token, options={"verify_signature": False}))


def _to_payload(data: dict[str, Any]) -> JwtPayload:
    return JwtPayload(
        sub=str(data.get("sub", "")),
        email=str(data.get("email", "")),
        role=str(data.get("role", "")),
        jti=data.get("jti"),
        iat=data.get("iat"),
        exp=data.get("exp"),
    )
