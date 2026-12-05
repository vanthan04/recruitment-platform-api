"""Recruiter-private review data on an application: a star, and internal notes.

Kept apart from IJobApplicationRepository on purpose. The JobApplication
entity and ApplicationResponseDto are also what the *candidate* sees; keeping
this data out of them means no candidate-facing path can return it by
accident. It also lets the star be written as its own column, so toggling it
can never overwrite a status change made at the same time from a stale copy.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

# The longest note accepted (mirrored by AddApplicationNoteDto).
APPLICATION_NOTE_MAX_LENGTH = 2000


@dataclass(frozen=True, kw_only=True)
class ApplicationNoteRecord:
    id: str
    application_id: str
    # None once the author's account has been deleted: attribution only.
    author_id: str | None
    content: str
    created_at: datetime


@dataclass(frozen=True, kw_only=True)
class CreateApplicationNoteInput:
    application_id: str
    author_id: str
    content: str


class IApplicationAnnotationRepository(ABC):
    @abstractmethod
    async def find_notes(self, application_id: str) -> list[ApplicationNoteRecord]:
        """Newest first."""

    @abstractmethod
    async def find_note(self, note_id: str) -> ApplicationNoteRecord | None: ...

    @abstractmethod
    async def create_note(self, input: CreateApplicationNoteInput) -> ApplicationNoteRecord: ...

    @abstractmethod
    async def delete_note(self, note_id: str) -> None: ...

    @abstractmethod
    async def set_starred(self, application_id: str, starred_at: datetime | None) -> None:
        """``None`` unstars. Touches only the star, never the application's status."""

    @abstractmethod
    async def find_starred_application_ids(self, application_ids: list[str]) -> set[str]:
        """Which of these applications are starred, in one query."""
