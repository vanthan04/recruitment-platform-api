from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class CvUploadParams:
    key: str
    content: bytes
    mime_type: str


class ICvStoragePort(ABC):
    @abstractmethod
    async def upload(self, params: CvUploadParams) -> None: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    @abstractmethod
    async def get_download_url(self, key: str, download_filename: str) -> str: ...

    @abstractmethod
    async def download_buffer(self, key: str) -> bytes:
        """Raw bytes for server-side processing only (AI CV text extraction);
        never used to serve a file back to a client."""
