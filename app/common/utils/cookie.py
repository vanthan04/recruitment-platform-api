"""Minimal cookie-header parser — the counterpart of common/utils/cookie.util.ts.

Used where a raw ``Cookie`` header is all there is: the Socket.IO handshake
reads the httpOnly ``access_token`` cookie off it (the browser can't set an
Authorization header for a socket).
"""

from __future__ import annotations

from urllib.parse import unquote


def parse_cookie(cookie_header: str | None, name: str) -> str | None:
    if not cookie_header:
        return None
    for part in cookie_header.split(";"):
        key, eq, value = part.partition("=")
        if not eq:
            continue
        if key.strip() == name:
            return unquote(value.strip())
    return None
