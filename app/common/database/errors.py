"""Database errors the global exception handler understands.

Counterparts of the Prisma error codes the NestJS filter mapped:
P2002 (unique) -> 409, P2025 (record gone) -> 404, P2003 (foreign key) -> 400.
"""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

UNIQUE_VIOLATION = "23505"
FOREIGN_KEY_VIOLATION = "23503"


class RecordNotFoundError(Exception):
    """A write targeted a row that no longer exists (Prisma P2025) — e.g. a
    concurrent delete between a handler's existence check and its update."""


def sqlstate(error: IntegrityError) -> str | None:
    orig = error.orig
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def is_unique_violation(error: BaseException) -> bool:
    return isinstance(error, IntegrityError) and sqlstate(error) == UNIQUE_VIOLATION


def unique_constraint_name(error: IntegrityError) -> str | None:
    """Name of the violated constraint/index — needed when a table has several
    unique constraints and the caller must tell them apart (e.g. a company's
    slug vs. its one-active-company-per-owner partial index)."""
    orig = error.orig
    cause = getattr(orig, "__cause__", None)
    return getattr(orig, "constraint_name", None) or getattr(cause, "constraint_name", None)
