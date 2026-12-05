from __future__ import annotations

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass

from app.modules.interview.application.ports.interview_room_provider_port import IceServer


@dataclass(frozen=True, kw_only=True)
class IceConfig:
    stun_urls: list[str]
    turn_urls: list[str]
    turn_secret: str | None = None
    """coturn ``static-auth-secret`` (use-auth-secret mode). TURN is offered only
    when this and ``turn_urls`` are set."""
    ttl_seconds: int = 3600


def parse_url_list(value: str | None) -> list[str]:
    """``"a, b,,c"`` -> ``["a", "b", "c"]``; None/blank -> ``[]``."""
    return [u.strip() for u in (value or "").split(",") if u.strip()]


def build_ice_servers(
    config: IceConfig, user_id: str, now_ms: int | None = None
) -> list[IceServer]:
    """ICE servers for one participant. STUN is public and unauthenticated. TURN
    uses the time-limited credential scheme of coturn's REST API / TURN REST
    draft: username = ``"<expiryUnixSeconds>:<userId>"``, credential =
    base64(HMAC-SHA1(secret, username)). The shared secret never leaves the
    server and each credential stops working after ``ttl_seconds``."""
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    servers: list[IceServer] = []
    if config.stun_urls:
        servers.append(IceServer(urls=list(config.stun_urls)))

    if config.turn_urls and config.turn_secret:
        expiry = now_ms // 1000 + config.ttl_seconds
        username = f"{expiry}:{user_id}"
        digest = hmac.new(config.turn_secret.encode(), username.encode(), hashlib.sha1).digest()
        servers.append(
            IceServer(
                urls=list(config.turn_urls),
                username=username,
                credential=base64.b64encode(digest).decode(),
            )
        )
    return servers
