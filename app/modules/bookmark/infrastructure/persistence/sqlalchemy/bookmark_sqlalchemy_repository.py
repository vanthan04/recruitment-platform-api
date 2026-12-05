"""Single SQLAlchemy implementation of IBookmarkRepository.

A toggle-style join table has no second persistence implementation to justify
the infra-repository / sqlalchemy-repository / mapper split, so this one class
does all three (as BookmarkPrismaRepository did)."""

from __future__ import annotations

from sqlalchemy import delete, func, select

from app.common.database.database import Database
from app.common.database.models import BookmarkModel
from app.modules.bookmark.domain.entities.bookmark import Bookmark
from app.modules.bookmark.domain.repositories.bookmark_repository import (
    IBookmarkRepository,
    PaginatedBookmarks,
)


def _to_domain(raw: BookmarkModel) -> Bookmark:
    return Bookmark(
        id=raw.id,
        user_id=raw.user_id,
        job_id=raw.job_id,
        created_at=raw.created_at,
        updated_at=raw.created_at,
    )


class BookmarkSqlAlchemyRepository(IBookmarkRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_user_id_and_job_id(self, user_id: str, job_id: str) -> Bookmark | None:
        async with self._db.session() as s:
            raw = await s.scalar(
                select(BookmarkModel).where(
                    BookmarkModel.user_id == user_id, BookmarkModel.job_id == job_id
                )
            )
            return _to_domain(raw) if raw else None

    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedBookmarks:
        # No job join: callers that need job details resolve them separately,
        # as in Nest (eager-loading the job row was pure waste on every request).
        where = BookmarkModel.user_id == user_id
        async with self._db.session() as s:
            rows = (
                await s.scalars(
                    select(BookmarkModel)
                    .where(where)
                    .order_by(BookmarkModel.created_at.desc())
                    .offset(skip)
                    .limit(take)
                )
            ).all()
            total = await s.scalar(select(func.count()).select_from(BookmarkModel).where(where))
        return PaginatedBookmarks(bookmarks=[_to_domain(r) for r in rows], total=total or 0)

    async def save(self, bookmark: Bookmark) -> Bookmark:
        async with self._db.transaction() as s:
            raw = BookmarkModel(id=bookmark.id, user_id=bookmark.user_id, job_id=bookmark.job_id)
            s.add(raw)
            await s.flush()
            return _to_domain(raw)

    async def delete(self, user_id: str, job_id: str) -> None:
        # A bulk DELETE, not a load-then-delete: two near-simultaneous
        # un-bookmarks both succeed, the loser just affects zero rows.
        async with self._db.transaction() as s:
            await s.execute(
                delete(BookmarkModel).where(
                    BookmarkModel.user_id == user_id, BookmarkModel.job_id == job_id
                )
            )
