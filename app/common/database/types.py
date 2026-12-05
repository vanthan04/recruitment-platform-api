"""Column types matching what Prisma generated."""

from __future__ import annotations

import enum

from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import TIMESTAMP

# Prisma `DateTime` = TIMESTAMP(3) WITHOUT TIME ZONE, always UTC.
Timestamp = TIMESTAMP(precision=3, timezone=False)


def pg_enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    """An existing Postgres enum type created by a Prisma migration (never created here)."""
    return SAEnum(
        enum_cls,
        name=name,
        create_type=False,
        native_enum=True,
        values_callable=lambda e: [m.value for m in e],
    )
