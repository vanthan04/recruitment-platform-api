"""What S3StorageProvider and SupabaseStorageProvider share: both talk to an
S3 API through boto3, whose blocking calls run in a worker thread."""

from __future__ import annotations

import asyncio
import logging
import posixpath
import uuid
from abc import abstractmethod
from functools import cached_property
from typing import Any

import boto3
from botocore.config import Config

from app.common.exceptions.http_exception import HttpException
from app.modules.file_upload.domain.providers.file_storage_provider import (
    IFileStorageProvider,
    UploadBufferParams,
    UploadedFile,
)

logger = logging.getLogger(__name__)

DEFAULT_SIGNED_URL_EXPIRY_SECONDS = 300
# Without these, a network partition or a hung S3-compatible endpoint falls
# back to much longer socket defaults: every caller awaits this inline in a
# request handler, so that hang becomes the request's hang too.
S3_CONNECTION_TIMEOUT_SECONDS = 5
S3_REQUEST_TIMEOUT_SECONDS = 15
S3_MAX_ATTEMPTS = 3


class S3CompatibleStorage(IFileStorageProvider):
    def __init__(
        self,
        *,
        bucket: str,
        region: str | None,
        access_key: str | None,
        secret_key: str | None,
        endpoint: str | None,
        force_path_style: bool,
    ) -> None:
        self._bucket = bucket
        self._region = region
        self._access_key = access_key
        self._secret_key = secret_key
        self._endpoint_url = endpoint
        self._force_path_style = force_path_style

    @cached_property
    def _client(self) -> Any:
        # Created on first use: building the app (and every test) needs no credentials.
        return boto3.client(
            "s3",
            region_name=self._region,
            aws_access_key_id=self._access_key,
            aws_secret_access_key=self._secret_key,
            endpoint_url=self._endpoint_url,
            config=Config(
                connect_timeout=S3_CONNECTION_TIMEOUT_SECONDS,
                read_timeout=S3_REQUEST_TIMEOUT_SECONDS,
                retries={"max_attempts": S3_MAX_ATTEMPTS, "mode": "standard"},
                s3={"addressing_style": "path" if self._force_path_style else "auto"},
                signature_version="s3v4",
            ),
        )

    @abstractmethod
    def _public_url(self, key: str) -> str:
        """The URL ``upload`` returns for an object it stored under ``key``."""

    @abstractmethod
    def _key_from_url(self, file_url: str) -> str | None:
        """The key back from a URL ``_public_url`` produced (``None``: not ours)."""

    async def upload(self, file: UploadedFile, folder: str | None = None) -> str:
        # `path.extname(originalname)`: the client's extension, never its name.
        extension = posixpath.splitext(file.original_name)[1]
        key = f"{folder or 'general'}/{uuid.uuid4()}{extension}"
        try:
            await asyncio.to_thread(
                self._client.put_object,
                Bucket=self._bucket,
                Key=key,
                Body=file.content,
                ContentType=file.mime_type,
            )
        except Exception:
            logger.exception("Failed to upload to storage (key: %s)", key)
            raise HttpException(500, "Failed to upload file. Please try again later.") from None
        return self._public_url(key)

    async def delete(self, file_url: str) -> None:
        key = self._key_from_url(file_url)
        if key:
            await self.delete_by_key(key)

    async def upload_buffer(self, params: UploadBufferParams) -> None:
        try:
            await asyncio.to_thread(
                self._client.put_object,
                Bucket=self._bucket,
                Key=params.key,
                Body=params.content,
                ContentType=params.mime_type,
            )
        except Exception:
            # The real SDK message (endpoint/host details, credential hints) is
            # logged server-side only; the client gets a fixed generic message.
            logger.exception("Failed to upload buffer to storage (key: %s)", params.key)
            raise HttpException(500, "Failed to upload file. Please try again later.") from None

    async def delete_by_key(self, key: str) -> None:
        try:
            await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)
        except Exception as error:
            logger.error("Failed to delete storage object %s: %s", key, error)

    async def get_signed_url(
        self,
        key: str,
        *,
        expires_in_seconds: int | None = None,
        download_filename: str | None = None,
    ) -> str:
        params: dict[str, Any] = {"Bucket": self._bucket, "Key": key}
        if download_filename:
            cleaned = download_filename.replace('"', "")
            params["ResponseContentDisposition"] = f'attachment; filename="{cleaned}"'
        return await asyncio.to_thread(
            self._client.generate_presigned_url,
            "get_object",
            Params=params,
            ExpiresIn=expires_in_seconds or DEFAULT_SIGNED_URL_EXPIRY_SECONDS,
        )

    async def download_buffer(self, key: str) -> bytes:
        def read() -> bytes:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()

        try:
            return await asyncio.to_thread(read)
        except Exception:
            logger.exception("Failed to download storage object %s", key)
            raise HttpException(500, "Failed to read file. Please try again later.") from None
