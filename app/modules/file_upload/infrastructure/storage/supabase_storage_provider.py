from __future__ import annotations

from app.common.config.settings import Settings
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from app.modules.file_upload.infrastructure.storage.s3_storage_provider import _hostname


class SupabaseStorageProvider(IFileStorageProvider):
    def __init__(self, settings: Settings) -> None:
        self._endpoint = (
            f"https://{settings.supabase_project_ref}.storage.supabase.co/storage/v1/s3"
        )
        base = settings.supabase_public_url_base
        self._public_url_base = base.rstrip("/") if base else None

    def is_owned_url(self, url: str) -> bool:
        host = _hostname(url)
        if host is None:
            return False
        if self._public_url_base:
            public_host = _hostname(self._public_url_base)
            return public_host is not None and host == public_host
        # Path-style: any URL on the project's storage host is ours.
        return host == _hostname(self._endpoint)
