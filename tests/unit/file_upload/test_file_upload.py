"""Port of the file-upload specs: upload-file.command, the file signature
check, and the s3-/supabase-storage.provider specs."""

from __future__ import annotations

import re
from typing import Any
from unittest.mock import MagicMock, create_autospec

import pytest

from app.common.exceptions.http_exception import HttpException
from app.modules.file_upload.application.commands.upload_file_command import (
    UploadFileCommand,
    UploadFileHandler,
)
from app.modules.file_upload.domain.domain_services.file_upload_domain_service import (
    FileUploadDomainService,
)
from app.modules.file_upload.domain.exceptions.file_upload_exceptions import (
    FileMissingException,
    InvalidFileTypeException,
)
from app.modules.file_upload.domain.providers.file_storage_provider import (
    IFileStorageProvider,
    UploadedFile,
)
from app.modules.file_upload.infrastructure.storage.s3_storage_provider import S3StorageProvider
from app.modules.file_upload.infrastructure.storage.supabase_storage_provider import (
    SupabaseStorageProvider,
)
from tests.factories import make_settings

PNG_BYTES = bytes.fromhex("89504e470d0a1a0a")
PDF_BYTES = bytes.fromhex("255044462d312e34")  # "%PDF-1.4"
UUID = "[0-9a-f-]{36}"


def make_file(**overrides: Any) -> UploadedFile:
    fields: dict[str, Any] = {
        "original_name": "avatar.png",
        "mime_type": "image/png",
        "size": 1024,
        "content": PNG_BYTES,
    }
    fields.update(overrides)
    return UploadedFile(**fields)


# ─── UploadFileHandler ───────────────────────────────────────


class TestUploadFileHandler:
    def setup_method(self) -> None:
        self.storage = create_autospec(IFileStorageProvider, instance=True)
        self.handler = UploadFileHandler(self.storage)

    async def test_no_file_is_file_missing(self) -> None:
        with pytest.raises(FileMissingException) as error:
            await self.handler.execute(UploadFileCommand(None))
        assert (error.value.code, error.value.message) == (
            "FILE_UPLOAD_MISSING_FILE",
            "No file was provided",
        )
        self.storage.upload.assert_not_called()

    async def test_a_type_outside_the_default_allowlist_is_refused(self) -> None:
        with pytest.raises(InvalidFileTypeException) as error:
            await self.handler.execute(
                UploadFileCommand(make_file(mime_type="application/x-msdownload"))
            )
        assert error.value.code == "FILE_UPLOAD_INVALID_TYPE"
        assert error.value.message == 'File type "application/x-msdownload" is not allowed'
        self.storage.upload.assert_not_called()

    async def test_uploads_and_returns_the_url_for_an_allowed_type(self) -> None:
        self.storage.upload.return_value = "https://cdn.example.com/avatar.png"
        result = await self.handler.execute(UploadFileCommand(make_file(), "avatars"))
        assert result.model_dump(exclude_unset=True) == {
            "url": "https://cdn.example.com/avatar.png"
        }
        file, folder = self.storage.upload.call_args.args
        assert (file.mime_type, folder) == ("image/png", "avatars")

    async def test_respects_a_custom_allowlist(self) -> None:
        self.storage.upload.return_value = "https://cdn.example.com/cv.pdf"
        result = await self.handler.execute(
            UploadFileCommand(
                make_file(original_name="cv.pdf", mime_type="application/pdf", content=PDF_BYTES),
                "cvs",
                ["application/pdf"],
            )
        )
        assert result.url == "https://cdn.example.com/cv.pdf"

    async def test_refuses_a_valid_image_outside_a_custom_allowlist(self) -> None:
        with pytest.raises(InvalidFileTypeException):
            await self.handler.execute(UploadFileCommand(make_file(), "cvs", ["application/pdf"]))

    async def test_refuses_content_not_matching_the_declared_type(self) -> None:
        with pytest.raises(InvalidFileTypeException):
            await self.handler.execute(UploadFileCommand(make_file(content=b"fake"), "avatars"))
        self.storage.upload.assert_not_called()

    async def test_chat_attachments_go_private_with_a_key_not_a_url(self) -> None:
        result = await self.handler.execute(
            UploadFileCommand(
                make_file(
                    original_name="resume.pdf", mime_type="application/pdf", content=PDF_BYTES
                ),
                "chat-attachments",
                ["application/pdf"],
            )
        )
        self.storage.upload.assert_not_called()
        (params,) = self.storage.upload_buffer.call_args.args
        assert re.fullmatch(rf"chat-attachments/{UUID}\.pdf", params.key)
        assert (params.content, params.mime_type) == (PDF_BYTES, "application/pdf")
        assert result.model_dump(exclude_unset=True) == {"key": params.key}

    async def test_the_private_key_never_uses_the_client_file_name(self) -> None:
        result = await self.handler.execute(
            UploadFileCommand(
                make_file(
                    original_name="../../etc/passwd.pdf",
                    mime_type="application/pdf",
                    content=PDF_BYTES,
                ),
                "chat-attachments",
                ["application/pdf"],
            )
        )
        assert result.key is not None
        assert re.fullmatch(rf"chat-attachments/{UUID}\.pdf", result.key)


# ─── FileUploadDomainService ─────────────────────────────────

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class TestValidateFileSignature:
    @pytest.mark.parametrize(
        ("mime_type", "content"),
        [
            ("image/png", PNG_BYTES),
            ("image/jpeg", bytes.fromhex("FFD8FFE0")),
            ("image/gif", b"GIF89a"),
            ("application/pdf", PDF_BYTES),
            ("application/msword", bytes.fromhex("D0CF11E0A1B11AE1")),
            (DOCX, bytes.fromhex("504B0304")),
            (DOCX, bytes.fromhex("504B0506")),
            (DOCX, bytes.fromhex("504B0708")),
            ("image/webp", b"RIFF\x00\x00\x00\x00WEBPVP8 "),
            ("text/plain", b"anything"),  # no known signature: the allowlist decides
        ],
    )
    def test_accepts_matching_content(self, mime_type: str, content: bytes) -> None:
        FileUploadDomainService.validate_file_signature(
            make_file(mime_type=mime_type, content=content)
        )

    @pytest.mark.parametrize(
        ("mime_type", "content"),
        [
            ("image/png", b"fake"),
            ("image/png", b"\x89P"),  # shorter than the signature
            ("application/pdf", PNG_BYTES),
            (DOCX, b"PK\x01\x02"),
            ("image/webp", b"RIFF\x00\x00\x00\x00WAVE"),  # a RIFF that is not WebP
            ("image/webp", b"RIFF\x00\x00\x00\x00WEB"),  # too short
        ],
    )
    def test_refuses_spoofed_content(self, mime_type: str, content: bytes) -> None:
        with pytest.raises(InvalidFileTypeException):
            FileUploadDomainService.validate_file_signature(
                make_file(mime_type=mime_type, content=content)
            )


# ─── S3StorageProvider ───────────────────────────────────────


def s3(**overrides: Any) -> tuple[S3StorageProvider, MagicMock]:
    settings: dict[str, Any] = {
        "s3_region": "ap-southeast-1",
        "s3_bucket": "my-bucket",
        "s3_access_key": "access-key",
        "s3_secret_key": "secret-key",
    }
    settings.update(overrides)
    provider = S3StorageProvider(make_settings(**settings))
    client = MagicMock()
    provider._client = client  # type: ignore[misc]
    return provider, client


class TestS3StorageProviderUpload:
    async def test_uploads_under_a_folder_prefixed_key_and_returns_the_aws_url(self) -> None:
        provider, client = s3()
        url = await provider.upload(make_file(content=b"fake"), "avatars")
        client.put_object.assert_called_once()
        kwargs = client.put_object.call_args.kwargs
        assert kwargs["Bucket"] == "my-bucket"
        assert re.fullmatch(rf"avatars/{UUID}\.png", kwargs["Key"])
        assert (kwargs["Body"], kwargs["ContentType"]) == (b"fake", "image/png")
        assert re.fullmatch(
            rf"https://my-bucket\.s3\.ap-southeast-1\.amazonaws\.com/avatars/{UUID}\.png", url
        )

    async def test_defaults_to_the_general_folder(self) -> None:
        provider, client = s3()
        await provider.upload(make_file())
        assert client.put_object.call_args.kwargs["Key"].startswith("general/")

    async def test_returns_a_custom_endpoint_url(self) -> None:
        provider, _ = s3(s3_endpoint="https://minio.internal")
        url = await provider.upload(make_file(), "avatars")
        assert re.fullmatch(rf"https://minio\.internal/my-bucket/avatars/{UUID}\.png", url)

    async def test_keeps_only_the_extension_of_the_client_name(self) -> None:
        provider, client = s3()
        await provider.upload(make_file(original_name="my photo.final.JPG"), "avatars")
        assert re.fullmatch(rf"avatars/{UUID}\.JPG", client.put_object.call_args.kwargs["Key"])
        await provider.upload(make_file(original_name="noext"), "avatars")
        assert re.fullmatch(rf"avatars/{UUID}", client.put_object.call_args.kwargs["Key"])

    async def test_a_failure_is_a_generic_500(self) -> None:
        provider, client = s3()
        client.put_object.side_effect = RuntimeError("endpoint secret-host.internal unreachable")
        with pytest.raises(HttpException) as error:
            await provider.upload(make_file())
        assert (error.value.status_code, error.value.message) == (
            500,
            "Failed to upload file. Please try again later.",
        )


class TestS3StorageProviderDelete:
    async def test_extracts_the_key_from_a_path_style_url(self) -> None:
        provider, client = s3(s3_endpoint="https://minio.internal")
        await provider.delete("https://minio.internal/my-bucket/avatars/abc.png")
        client.delete_object.assert_called_once_with(Bucket="my-bucket", Key="avatars/abc.png")

    async def test_extracts_the_key_from_the_aws_url_via_the_com_fallback(self) -> None:
        provider, client = s3()
        await provider.delete("https://my-bucket.s3.ap-southeast-1.amazonaws.com/avatars/abc.png")
        client.delete_object.assert_called_once_with(Bucket="my-bucket", Key="avatars/abc.png")

    async def test_swallows_a_failure(self) -> None:
        provider, client = s3()
        client.delete_object.side_effect = RuntimeError("gone")
        await provider.delete("https://my-bucket.s3.ap-southeast-1.amazonaws.com/avatars/abc.png")

    async def test_ignores_a_url_with_no_key(self) -> None:
        provider, client = s3()
        await provider.delete("https://example.org")
        client.delete_object.assert_not_called()


class TestS3StorageProviderIsOwnedUrl:
    def test_accepts_the_aws_url_of_this_bucket_and_region(self) -> None:
        provider, _ = s3()
        assert provider.is_owned_url("https://my-bucket.s3.ap-southeast-1.amazonaws.com/chat/x.pdf")

    def test_rejects_another_bucket(self) -> None:
        provider, _ = s3()
        assert not provider.is_owned_url(
            "https://attacker-bucket.s3.ap-southeast-1.amazonaws.com/x.pdf"
        )

    def test_rejects_an_external_url(self) -> None:
        provider, _ = s3()
        assert not provider.is_owned_url("https://attacker.example/track.png")

    def test_accepts_the_custom_endpoint_host(self) -> None:
        provider, _ = s3(s3_endpoint="https://minio.internal")
        assert provider.is_owned_url("https://minio.internal/my-bucket/chat/x.pdf")

    def test_rejects_another_host_with_a_custom_endpoint(self) -> None:
        provider, _ = s3(s3_endpoint="https://minio.internal")
        assert not provider.is_owned_url("https://attacker.example/my-bucket/chat/x.pdf")

    def test_rejects_a_malformed_url(self) -> None:
        provider, _ = s3()
        assert not provider.is_owned_url("not-a-url")


# ─── SupabaseStorageProvider ─────────────────────────────────


def supabase(**overrides: Any) -> tuple[SupabaseStorageProvider, MagicMock]:
    settings: dict[str, Any] = {
        "storage_provider": "supabase",
        "supabase_project_ref": "proj-ref",
        "supabase_s3_region": "ap-southeast-1",
        "supabase_s3_access_key": "access-key",
        "supabase_s3_secret_key": "secret-key",
        "supabase_storage_bucket": "my-bucket",
    }
    settings.update(overrides)
    provider = SupabaseStorageProvider(make_settings(**settings))
    client = MagicMock()
    provider._client = client  # type: ignore[misc]
    return provider, client


ENDPOINT = "https://proj-ref.storage.supabase.co/storage/v1/s3"


class TestSupabaseStorageProvider:
    def test_targets_the_project_storage_endpoint_with_forced_path_style(self) -> None:
        provider = SupabaseStorageProvider(
            make_settings(
                storage_provider="supabase",
                supabase_project_ref="proj-ref",
                supabase_s3_region="ap-southeast-1",
                supabase_s3_access_key="access-key",
                supabase_s3_secret_key="secret-key",
                supabase_storage_bucket="my-bucket",
            )
        )
        client = provider._client
        assert client.meta.endpoint_url == ENDPOINT
        assert client.meta.config.s3 == {"addressing_style": "path"}

    async def test_upload_returns_the_project_storage_url(self) -> None:
        provider, client = supabase()
        url = await provider.upload(make_file(), "avatars")
        assert re.fullmatch(rf"avatars/{UUID}\.png", client.put_object.call_args.kwargs["Key"])
        assert re.fullmatch(rf"{re.escape(ENDPOINT)}/my-bucket/avatars/{UUID}\.png", url)

    async def test_upload_returns_a_public_base_url_when_configured(self) -> None:
        provider, _ = supabase(supabase_public_url_base="https://cdn.example.com/public/")
        url = await provider.upload(make_file(), "avatars")
        assert re.fullmatch(rf"https://cdn\.example\.com/public/avatars/{UUID}\.png", url)

    async def test_upload_failure_is_a_generic_500(self) -> None:
        provider, client = supabase()
        client.put_object.side_effect = RuntimeError("boom")
        with pytest.raises(HttpException) as error:
            await provider.upload(make_file())
        assert error.value.status_code == 500

    async def test_delete_extracts_the_key_from_the_project_storage_url(self) -> None:
        provider, client = supabase()
        await provider.delete(f"{ENDPOINT}/my-bucket/avatars/abc.png")
        client.delete_object.assert_called_once_with(Bucket="my-bucket", Key="avatars/abc.png")

    async def test_delete_extracts_the_key_from_a_public_base_url(self) -> None:
        provider, client = supabase(supabase_public_url_base="https://cdn.example.com/public")
        await provider.delete("https://cdn.example.com/public/avatars/abc.png")
        client.delete_object.assert_called_once_with(Bucket="my-bucket", Key="avatars/abc.png")

    async def test_delete_swallows_a_failure(self) -> None:
        provider, client = supabase()
        client.delete_object.side_effect = RuntimeError("gone")
        await provider.delete(f"{ENDPOINT}/my-bucket/avatars/abc.png")

    def test_owns_urls_on_the_project_storage_host(self) -> None:
        provider, _ = supabase()
        assert provider.is_owned_url(f"{ENDPOINT}/my-bucket/chat/x.pdf")
        assert not provider.is_owned_url(
            "https://other-ref.storage.supabase.co/storage/v1/s3/my-bucket/x.pdf"
        )
        assert not provider.is_owned_url("https://attacker.example/track.png")
        assert not provider.is_owned_url("not-a-url")

    def test_owns_only_the_public_base_host_when_configured(self) -> None:
        provider, _ = supabase(supabase_public_url_base="https://cdn.example.com/public")
        assert provider.is_owned_url("https://cdn.example.com/public/avatars/x.png")
        assert not provider.is_owned_url(f"{ENDPOINT}/my-bucket/chat/x.pdf")
