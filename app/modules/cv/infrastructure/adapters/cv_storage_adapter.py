from __future__ import annotations

from app.modules.cv.application.ports.cv_storage_port import CvUploadParams, ICvStoragePort
from app.modules.file_upload.domain.providers.file_storage_provider import (
    IFileStorageProvider,
    UploadBufferParams,
)

DOWNLOAD_URL_EXPIRY_SECONDS = 300


class CvStorageAdapter(ICvStoragePort):
    def __init__(self, storage_provider: IFileStorageProvider) -> None:
        self._storage = storage_provider

    async def upload(self, params: CvUploadParams) -> None:
        await self._storage.upload_buffer(
            UploadBufferParams(key=params.key, content=params.content, mime_type=params.mime_type)
        )

    async def delete(self, key: str) -> None:
        await self._storage.delete_by_key(key)

    async def get_download_url(self, key: str, download_filename: str) -> str:
        return await self._storage.get_signed_url(
            key,
            expires_in_seconds=DOWNLOAD_URL_EXPIRY_SECONDS,
            download_filename=download_filename,
        )

    async def download_buffer(self, key: str) -> bytes:
        return await self._storage.download_buffer(key)
