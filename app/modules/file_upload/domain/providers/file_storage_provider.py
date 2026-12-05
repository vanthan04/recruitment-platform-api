from __future__ import annotations

from abc import ABC, abstractmethod


class IFileStorageProvider(ABC):
    """File storage port (S3 / S3-compatible / Supabase Storage).

    Ported so far: ``is_owned_url`` (needed by the user module's avatar check).
    upload / delete / upload_buffer / delete_by_key / get_signed_url /
    download_buffer move over with the file-upload and CV modules.
    """

    @abstractmethod
    def is_owned_url(self, url: str) -> bool:
        """True only for URLs this app's own storage issued (never throws)."""
