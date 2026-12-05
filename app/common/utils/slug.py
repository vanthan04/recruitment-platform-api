"""URL slugs for companies, categories and skills (the NestJS ``generateUniqueSlug``)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Awaitable, Callable


def slug_base(name: str) -> str:
    """lower -> NFD -> strip combining marks (U+0300-U+036F) -> non [a-z0-9] runs
    to "-" -> trim dashes, the same steps as the NestJS implementation.

    Letters that are not "base letter + combining mark" stay out of [a-z0-9] and
    become dashes: "Đông Á" -> "ong-a", as in NestJS."""
    text = unicodedata.normalize("NFD", name.lower())
    text = re.sub("[̀-ͯ]", "", text)
    text = re.sub("[^a-z0-9]+", "-", text)
    return re.sub("^-+|-+$", "", text)


async def generate_unique_slug(name: str, exists: Callable[[str], Awaitable[bool]]) -> str:
    """``base``, then ``base-2``, ``base-3``... until ``exists`` says it is free.

    Check-then-insert, not atomic: the unique index on ``slug`` is the real guard."""
    base = slug_base(name)
    slug, suffix = base, 1
    while await exists(slug):
        suffix += 1
        slug = f"{base}-{suffix}"
    return slug
