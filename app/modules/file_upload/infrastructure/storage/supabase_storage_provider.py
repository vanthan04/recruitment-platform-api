from __future__ import annotations

from app.common.config.settings import Settings
from app.modules.file_upload.infrastructure.storage.s3_compatible_storage import (
    S3CompatibleStorage,
)
from app.modules.file_upload.infrastructure.storage.s3_storage_provider import (
    _hostname,
    _second_segment,
)


class SupabaseStorageProvider(S3CompatibleStorage):
    """Supabase Storage through its S3-compatible API. The endpoint and
    path-style addressing are fixed (Supabase requires both), not left to env."""

    def __init__(self, settings: Settings) -> None:
        endpoint = f"https://{settings.supabase_project_ref}.storage.supabase.co/storage/v1/s3"
        super().__init__(
            bucket=settings.supabase_storage_bucket or "",
            region=settings.supabase_s3_region,
            access_key=settings.supabase_s3_access_key,
            secret_key=settings.supabase_s3_secret_key,
            endpoint=endpoint,
            force_path_style=True,
        )
        self._endpoint = endpoint
        base = settings.supabase_public_url_base
        self._public_url_base = base.rstrip("/") if base else None

    def _public_url(self, key: str) -> str:
        # Supabase's S3 endpoint always needs a signature, even for a public
        # bucket: SUPABASE_PUBLIC_URL_BASE (its public-read domain) is what makes
        # the returned URL fetchable as-is.
        if self._public_url_base:
            return f"{self._public_url_base}/{key}"
        return f"{self._endpoint}/{self._bucket}/{key}"

    def _key_from_url(self, file_url: str) -> str | None:
        if self._public_url_base and file_url.startswith(f"{self._public_url_base}/"):
            return file_url[len(self._public_url_base) + 1 :]
        return _second_segment(file_url, f"{self._bucket}/")

    def is_owned_url(self, url: str) -> bool:
        host = _hostname(url)
        if host is None:
            return False
        if self._public_url_base:
            public_host = _hostname(self._public_url_base)
            return public_host is not None and host == public_host
        # Path-style: any URL on the project's storage host is ours.
        return host == _hostname(self._endpoint)
