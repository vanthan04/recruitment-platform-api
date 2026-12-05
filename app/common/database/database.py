"""Async SQLAlchemy engine/session (replaces modules/prisma).

The schema is still owned by the Prisma migrations of the NestJS repo while
both backends exist — the ORM models in each module's
``infrastructure/persistence`` *map* the existing tables, they don't create them.

Repositories open one short session per call (``db.session()`` to read,
``db.transaction()`` to write), the same "each call is its own statement /
``$transaction``" behavior every Prisma call had. That is what lets the
whole object graph be singletons (see common/di).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base shared by every module's ORM models (one metadata = one schema)."""


# Prisma-only connection-string parameters asyncpg would reject.
_PRISMA_ONLY_PARAMS = {"schema", "connection_limit", "pool_timeout", "pgbouncer", "socket_timeout"}


def to_async_url(database_url: str) -> str:
    """``postgresql://…?schema=public`` (Prisma style) -> ``postgresql+asyncpg://…``."""
    parts = urlsplit(database_url)
    scheme = parts.scheme
    if scheme in ("postgres", "postgresql"):
        scheme = "postgresql+asyncpg"
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key in _PRISMA_ONLY_PARAMS:
            continue
        if key == "sslmode":
            key = "ssl"
        query.append((key, value))
    return urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


class Database:
    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        self.engine: AsyncEngine = create_async_engine(
            to_async_url(database_url), echo=echo, pool_pre_ping=True
        )
        self._session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Read-only work; nothing is committed."""
        async with self._session_factory() as session:
            yield session

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """One atomic unit: committed on exit, rolled back on any exception."""
        async with self._session_factory() as session, session.begin():
            yield session

    async def ping(self) -> None:
        async with self.session() as session:
            await session.execute(text("SELECT 1"))

    async def dispose(self) -> None:
        await self.engine.dispose()
