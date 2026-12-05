from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class UploadBufferParams:
    key: str
    content: bytes
    mime_type: str


class IFileStorageProvider(ABC):
    """File storage port (S3 / S3-compatible / Supabase Storage).

    Not ported yet: ``upload`` / ``delete`` (provider-generated keys, public
    URLs), which move over with the ``POST /files/upload`` endpoint.
    """

    @abstractmethod
    async def upload_buffer(self, params: UploadBufferParams) -> None:
        """Upload to an explicit, caller-generated key. Used for private objects
        (e.g. CVs) whose key must follow a backend-controlled format."""

    @abstractmethod
    async def delete_by_key(self, key: str) -> None:
        """Delete an object by its exact key (failures are logged, never raised)."""

    @abstractmethod
    async def get_signed_url(
        self,
        key: str,
        *,
        expires_in_seconds: int | None = None,
        download_filename: str | None = None,
    ) -> str:
        """A time-limited signed URL to read a private object. ``download_filename``
        sets Content-Disposition so the browser saves it under that name."""

    @abstractmethod
    async def download_buffer(self, key: str) -> bytes:
        """An object's raw bytes, for server-side processing only (e.g. CV text
        extraction): never to hand a file back to a client."""

    @abstractmethod
    def is_owned_url(self, url: str) -> bool:
        """True only for URLs this app's own storage issued (never throws)."""
