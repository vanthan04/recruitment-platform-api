from __future__ import annotations

import hashlib
import secrets

_CODE_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def hash_token(token: str) -> str:
    """One-way SHA-256 for high-entropy tokens looked up by exact match
    (refresh tokens, verification codes, OAuth exchange codes). Same hex output
    as the NestJS version, so rows written by either backend stay valid."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_verification_code(length: int = 8) -> str:
    """Cryptographically random, short, human-typeable code for email flows."""
    return "".join(_CODE_ALPHABET[b % len(_CODE_ALPHABET)] for b in secrets.token_bytes(length))
