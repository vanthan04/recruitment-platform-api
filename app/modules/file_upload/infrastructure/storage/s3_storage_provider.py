from __future__ import annotations

from urllib.parse import urlsplit

from app.common.config.settings import Settings
from app.modules.file_upload.infrastructure.storage.s3_compatible_storage import (
    S3CompatibleStorage,
)


def _hostname(url: str) -> str | None:
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if not parts.scheme or not parts.hostname:
        return None
    return parts.hostname.lower()


def _second_segment(value: str, separator: str) -> str | None:
    """JavaScript's ``value.split(separator)[1]``: the text between the first
    and the second occurrence (``None`` when there is no occurrence)."""
    parts = value.split(separator)
    return parts[1] if len(parts) > 1 else None


class S3StorageProvider(S3CompatibleStorage):
    def __init__(self, settings: Settings) -> None:
        super().__init__(
            bucket=settings.s3_bucket or "",
            region=settings.s3_region,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            endpoint=settings.s3_endpoint,
            force_path_style=settings.s3_force_path_style,
        )
        self._region_name = settings.s3_region or ""
        self._endpoint = settings.s3_endpoint

    def _public_url(self, key: str) -> str:
        if self._endpoint:
            return f"{self._endpoint}/{self._bucket}/{key}"
        return f"https://{self._bucket}.s3.{self._region_name}.amazonaws.com/{key}"

    def _key_from_url(self, file_url: str) -> str | None:
        # `url.split(`${bucket}/`)[1] || url.split('.com/')[1]`: the path-style
        # URL first, then the AWS virtual-hosted one.
        return _second_segment(file_url, f"{self._bucket}/") or _second_segment(file_url, ".com/")

    def is_owned_url(self, url: str) -> bool:
        host = _hostname(url)
        if host is None:
            return False
        if self._endpoint:
            # Path-style (LocalStack/MinIO/R2): the bucket is a path segment, so
            # any URL on the configured endpoint host is ours.
            endpoint_host = _hostname(self._endpoint)
            return endpoint_host is not None and host == endpoint_host
        # Virtual-hosted-style AWS S3: <bucket>.s3.<region>.amazonaws.com
        return host == f"{self._bucket}.s3.{self._region_name}.amazonaws.com".lower()
