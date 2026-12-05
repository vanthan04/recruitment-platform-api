from __future__ import annotations

import re

PASSWORD_MIN_LENGTH = 8
# bcrypt silently truncates at 72 bytes; capping input length also avoids
# hashing pathologically long request bodies.
PASSWORD_MAX_LENGTH = 128

# Not a strength meter — a floor rejecting all-digit PINs and bare words.
_PASSWORD_STRENGTH = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).+$", re.S)

STRONG_PASSWORD_MESSAGE = "Password must contain at least one letter and one number"


def is_strong_password(value: object) -> bool:
    return isinstance(value, str) and bool(_PASSWORD_STRENGTH.match(value))
