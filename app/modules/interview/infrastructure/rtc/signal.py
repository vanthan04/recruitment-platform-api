"""Validation of WebRTC signaling messages relayed by the /rtc gateway."""

from __future__ import annotations

from typing import Any

from app.modules.chat.infrastructure.gateways.ws_validate import WsValidationException

# Real SDPs are a few KB; this is generous while still bounding what one message
# can make the server relay.
MAX_SDP_LENGTH = 20_000
MAX_CANDIDATE_LENGTH = 2_000
_MAX_ID_LENGTH = 100
_DESCRIPTION_TYPES = ("offer", "answer", "pranswer", "rollback")


def _optional_string(value: Any, field: str, max_len: int) -> Any:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > max_len:
        raise WsValidationException(f"Invalid {field}")
    return value


def _is_int(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and value.is_integer())


def parse_signal_payload(raw: Any) -> dict[str, Any]:
    """Validates and re-builds a signaling message from untrusted input. Only
    whitelisted fields are copied, so nothing extra can ride along to the other
    participant. The server never interprets the SDP/candidate — it only checks
    shape and size and relays it. Exactly one of ``description`` / ``candidate``,
    as in the WebRTC "perfect negotiation" pattern."""
    if not isinstance(raw, dict):
        raise WsValidationException("Invalid signal")
    if any(k not in ("description", "candidate") for k in raw):
        raise WsValidationException("Invalid signal")

    # `undefined` (missing) and `null` are not the same in the Nest version: a
    # null value counts as present. JSON has no undefined, so present = key sent.
    has_description = "description" in raw
    has_candidate = "candidate" in raw
    if has_description == has_candidate:
        raise WsValidationException("Signal must contain exactly one of description or candidate")

    if has_description:
        d = raw["description"]
        if (
            not isinstance(d, dict)
            or not isinstance(d.get("type"), str)
            or d["type"] not in _DESCRIPTION_TYPES
        ):
            raise WsValidationException("Invalid description")
        kind = d["type"]
        sdp = d.get("sdp")
        if "sdp" in d and not isinstance(sdp, str):
            raise WsValidationException("Invalid description")
        if isinstance(sdp, str) and len(sdp) > MAX_SDP_LENGTH:
            raise WsValidationException("Description too large")
        # Everything except a rollback carries an SDP.
        if kind != "rollback" and not sdp:
            raise WsValidationException("Invalid description")
        description: dict[str, Any] = {"type": kind}
        if sdp:
            description["sdp"] = sdp
        return {"description": description}

    c = raw["candidate"]
    if not isinstance(c, dict) or not isinstance(c.get("candidate"), str):
        raise WsValidationException("Invalid candidate")
    if len(c["candidate"]) > MAX_CANDIDATE_LENGTH:
        raise WsValidationException("Candidate too large")
    index = c.get("sdpMLineIndex")
    if index is not None and (not _is_int(index) or index < 0 or index > 255):
        raise WsValidationException("Invalid candidate")

    candidate: dict[str, Any] = {"candidate": c["candidate"]}
    # Keys the client left out stay out (`undefined` is dropped by JSON).
    for key in ("sdpMid", "sdpMLineIndex", "usernameFragment"):
        if key not in c:
            continue
        if key == "sdpMLineIndex":
            candidate[key] = int(index) if index is not None else None
        else:
            candidate[key] = _optional_string(c[key], "candidate", _MAX_ID_LENGTH)
    return {"candidate": candidate}
