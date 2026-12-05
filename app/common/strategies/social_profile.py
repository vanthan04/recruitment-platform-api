from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class SocialProfile:
    provider: Literal["GOOGLE", "FACEBOOK"]
    provider_id: str
    email: str
    full_name: str | None
    avatar_url: str | None = None


@dataclass(frozen=True)
class SocialProfileError:
    """The provider authenticated the user but we can't use the profile (e.g. no email)."""

    error: str
