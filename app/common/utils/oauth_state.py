"""CSRF protection for the OAuth login flow (port of oauth-state.util.ts).

The initiation route mints a random nonce, stores it in a short-lived cookie
and sends it to the provider inside ``state``; the callback verifies the
cookie matches the echoed ``state`` before logging anyone in. Without it an
attacker could replay their own callback URL into a victim's browser and log
the victim into the attacker's account (login CSRF).
"""

from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass

OAUTH_STATE_COOKIE = "oauth_csrf_state"
OAUTH_STATE_MAX_AGE_SECONDS = 10 * 60
# Scoped to /auth so the cookie doesn't ride along on unrelated requests.
OAUTH_STATE_COOKIE_PATH = "/api/v1/auth"


def oauth_state_cookie_options(is_production: bool) -> dict:
    # Lax, not Strict: the callback is a top-level GET navigation *from* the
    # provider's domain, which Lax still sends the cookie on.
    return {
        "httponly": True,
        "secure": is_production,
        "samesite": "lax",
        "max_age": OAUTH_STATE_MAX_AGE_SECONDS,
        "path": OAUTH_STATE_COOKIE_PATH,
    }


def build_oauth_state(nonce: str, role: str | None = None) -> str:
    return f"{nonce}.{role}" if role else nonce


@dataclass(frozen=True)
class ParsedOAuthState:
    nonce: str
    role: str | None


def parse_oauth_state(state: str | None) -> ParsedOAuthState | None:
    if not state:
        return None
    parts = state.split(".")
    nonce = parts[0]
    role = parts[1] if len(parts) > 1 else None
    if not nonce:
        return None
    return ParsedOAuthState(nonce=nonce, role=role or None)


def generate_oauth_nonce() -> str:
    return secrets.token_hex(24)


def is_valid_oauth_nonce(cookie_nonce: str | None, state_nonce: str | None) -> bool:
    """Constant-time comparison — this is a CSRF token, not a public value."""
    if not cookie_nonce or not state_nonce:
        return False
    return hmac.compare_digest(cookie_nonce.encode(), state_nonce.encode())
