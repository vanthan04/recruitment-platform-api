"""Port of the NestJS cv-module specs (entity, domain service, commands, queries),
plus the S3 side of the storage providers that the module now uses."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec
from urllib.parse import parse_qs, urlsplit

import pytest

from app.common.events.event_bus import EventBus
from app.common.exceptions.domain_exception import UnauthorizedDomainException
from app.common.exceptions.http_exception import HttpException
from app.common.utils.time import utcnow
from app.modules.cv.application.commands.create_cv_command import (
    CreateCvCommand,
    CreateCvHandler,
)
from app.modules.cv.application.commands.delete_cv_command import (
    DeleteCvCommand,
    DeleteCvHandler,
)
from app.modules.cv.application.commands.publish_cv_command import (
    PublishCvCommand,
    PublishCvHandler,
)
from app.modules.cv.application.commands.purge_deleted_cvs_command import (
    RETENTION_DAYS,
    PurgeDeletedCvsCommand,
    PurgeDeletedCvsHandler,
)
from app.modules.cv.application.commands.update_cv_command import (
    UpdateCvCommand,
    UpdateCvHandler,
    UpdateCvInput,
)
from app.modules.cv.application.ports.cv_storage_port import CvUploadParams, ICvStoragePort
from app.modules.cv.application.queries.download_cv_query import (
    DownloadCvHandler,
    DownloadCvQuery,
)
from app.modules.cv.application.queries.get_cv_query import GetCvHandler, GetCvQuery
from app.modules.cv.application.queries.list_my_cvs_query import (
    ListMyCvsHandler,
    ListMyCvsQuery,
)
from app.modules.cv.domain.domain_services.cv_domain_service import (
    CvDomainService,
    UploadedCvFile,
)
from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.exceptions.cv_exceptions import (
    CvAlreadyDeletedException,
    CvAlreadyDraftException,
    CvAlreadyPublishedException,
    CvDownloadAccessDeniedException,
    CvFileRequiredException,
    CvFileTooLargeException,
    CvInvalidFileTypeException,
    CvNotDeletedException,
    CvNotFoundException,
    CvOwnershipException,
    CvReferencedByActiveApplicationException,
    CvTitleRequiredException,
)
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.domain.value_objects.cv_file_type import CvFileType
from app.modules.cv.domain.value_objects.cv_status import CvStatus
from app.modules.cv.infrastructure.events.cv_uploaded_event import CV_UPLOADED_EVENT
from app.modules.file_upload.domain.providers.file_storage_provider import UploadBufferParams
from app.modules.file_upload.infrastructure.storage.s3_storage_provider import S3StorageProvider
from app.modules.file_upload.infrastructure.storage.supabase_storage_provider import (
    SupabaseStorageProvider,
)
from tests.factories import make_settings

PDF = b"%PDF-1.7 fake"
DOC = bytes.fromhex("D0CF11E0A1B11AE1") + b"rest"
DOCX = b"PK\x03\x04rest"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX = 10 * 1024 * 1024


def make_cv(**overrides: Any) -> Cv:
    fields: dict[str, Any] = {
        "id": "cv-1",
        "title": "Backend CV",
        "original_name": "me.pdf",
        "file_type": CvFileType.PDF,
        "mime_type": "application/pdf",
        "file_size": 100,
        "file_key": "cvs/candidate-1/2026/01/cv-1.pdf",
        "user_id": "candidate-1",
    }
    fields.update(overrides)
    return Cv(**fields)


def upload(content: bytes = PDF, mime: str = "application/pdf", size: int | None = None):
    return UploadedCvFile(
        original_name="me.pdf",
        mime_type=mime,
        size=len(content) if size is None else size,
        content=content,
    )


async def _echo(item: Any) -> Any:
    return item


@pytest.fixture
def cvs() -> AsyncMock:
    repo = create_autospec(ICvRepository, instance=True)
    repo.save.side_effect = _echo
    repo.update.side_effect = _echo
    repo.has_recruiter_access.return_value = False
    repo.has_active_application_reference.return_value = False
    return repo


@pytest.fixture
def storage() -> AsyncMock:
    port = create_autospec(ICvStoragePort, instance=True)
    port.get_download_url.return_value = "https://signed.example/cv"
    return port


@pytest.fixture
def events() -> MagicMock:
    return create_autospec(EventBus, instance=True)


# ─── Entity ──────────────────────────────────────────────


class TestCvEntity:
    def test_defaults_to_published(self) -> None:
        cv = make_cv()
        assert cv.status == CvStatus.PUBLISHED
        assert cv.is_published and not cv.is_draft and not cv.is_deleted

    def test_publish_twice_is_refused(self) -> None:
        with pytest.raises(CvAlreadyPublishedException):
            make_cv().publish()

    def test_unpublish_then_publish(self) -> None:
        cv = make_cv()
        cv.unpublish()
        assert cv.status == CvStatus.DRAFT
        cv.publish()
        assert cv.status == CvStatus.PUBLISHED

    def test_unpublish_a_draft_is_refused(self) -> None:
        with pytest.raises(CvAlreadyDraftException):
            make_cv(status=CvStatus.DRAFT).unpublish()

    def test_soft_delete_and_restore(self) -> None:
        cv = make_cv()
        cv.soft_delete()
        assert cv.is_deleted
        with pytest.raises(CvAlreadyDeletedException):
            cv.soft_delete()
        cv.restore()
        assert not cv.is_deleted
        with pytest.raises(CvNotDeletedException):
            cv.restore()

    def test_ensure_owner(self) -> None:
        make_cv().ensure_owner("candidate-1")
        with pytest.raises(UnauthorizedDomainException):
            make_cv().ensure_owner("someone-else")

    def test_update_title_trims(self) -> None:
        cv = make_cv()
        cv.update_title("  New title  ")
        assert cv.title == "New title"

    @pytest.mark.parametrize("title", ["", "   ", None])
    def test_update_title_refuses_empty(self, title: str | None) -> None:
        with pytest.raises(CvTitleRequiredException):
            make_cv().update_title(title)


# ─── Domain service ──────────────────────────────────────


class TestValidateUploadedFile:
    def test_missing_file(self) -> None:
        with pytest.raises(CvFileRequiredException):
            CvDomainService.validate_uploaded_file(None, MAX)

    def test_empty_file(self) -> None:
        with pytest.raises(CvFileRequiredException):
            CvDomainService.validate_uploaded_file(upload(b""), MAX)

    @pytest.mark.parametrize(
        ("content", "mime", "expected"),
        [
            (PDF, "application/pdf", CvFileType.PDF),
            (DOC, "application/msword", CvFileType.DOC),
            (DOCX, DOCX_MIME, CvFileType.DOCX),
            (b"PK\x05\x06rest", DOCX_MIME, CvFileType.DOCX),
            (b"PK\x07\x08rest", DOCX_MIME, CvFileType.DOCX),
        ],
    )
    def test_accepts_matching_signatures(self, content: bytes, mime: str, expected) -> None:
        assert CvDomainService.validate_uploaded_file(upload(content, mime), MAX) == expected

    def test_rejects_an_unsupported_mime_type(self) -> None:
        with pytest.raises(CvInvalidFileTypeException) as error:
            CvDomainService.validate_uploaded_file(upload(PDF, "image/png"), MAX)
        assert str(error.value) == (
            'Unsupported CV file type "image/png". Only PDF, DOC, and DOCX are allowed'
        )

    def test_rejects_a_spoofed_content_type(self) -> None:
        with pytest.raises(CvInvalidFileTypeException):
            CvDomainService.validate_uploaded_file(upload(b"MZ\x90\x00exe", "application/pdf"), MAX)

    def test_rejects_a_docx_that_is_not_a_zip(self) -> None:
        with pytest.raises(CvInvalidFileTypeException):
            CvDomainService.validate_uploaded_file(upload(PDF, DOCX_MIME), MAX)

    def test_rejects_a_file_over_the_limit(self) -> None:
        with pytest.raises(CvFileTooLargeException) as error:
            CvDomainService.validate_uploaded_file(upload(PDF, size=MAX + 1), MAX)
        assert str(error.value) == (
            f"CV file ({MAX + 1} bytes) exceeds the maximum allowed size ({MAX} bytes)"
        )


# ─── Commands ────────────────────────────────────────────


class TestCreateCvHandler:
    @pytest.fixture
    def handler(self, cvs, storage, events) -> CreateCvHandler:
        return CreateCvHandler(cvs, storage, make_settings(), events)

    async def test_uploads_saves_and_emits(self, handler, cvs, storage, events) -> None:
        result = await handler.execute(CreateCvCommand("candidate-1", "Backend CV", upload()))
        saved: Cv = cvs.save.await_args.args[0]
        now = utcnow()
        assert saved.file_key == f"cvs/candidate-1/{now.year}/{now.month:02d}/{saved.id}.pdf"
        assert (saved.file_type, saved.original_name, saved.file_size) == (
            CvFileType.PDF,
            "me.pdf",
            len(PDF),
        )
        storage.upload.assert_awaited_once_with(
            CvUploadParams(key=saved.file_key, content=PDF, mime_type="application/pdf")
        )
        name, event = events.emit.call_args.args
        assert name == CV_UPLOADED_EVENT
        assert (event.cv_id, event.user_id) == (saved.id, "candidate-1")
        assert result.id == saved.id
        assert "fileKey" not in result.model_dump(by_alias=True)

    async def test_the_key_never_uses_the_client_file_name(self, handler, cvs) -> None:
        file = UploadedCvFile(
            original_name="../../etc/passwd.pdf", mime_type="application/pdf", size=8, content=PDF
        )
        await handler.execute(CreateCvCommand("candidate-1", "t", file))
        assert re.fullmatch(
            r"cvs/candidate-1/\d{4}/\d{2}/[0-9a-f-]{36}\.pdf", cvs.save.await_args.args[0].file_key
        )

    async def test_invalid_file_uploads_nothing(self, handler, cvs, storage) -> None:
        with pytest.raises(CvInvalidFileTypeException):
            await handler.execute(CreateCvCommand("candidate-1", "t", upload(b"nope")))
        storage.upload.assert_not_called()
        cvs.save.assert_not_called()

    async def test_db_failure_removes_the_uploaded_object(
        self, handler, cvs, storage, events
    ) -> None:
        cvs.save.side_effect = RuntimeError("DB is down")
        with pytest.raises(RuntimeError, match="DB is down"):
            await handler.execute(CreateCvCommand("candidate-1", "t", upload()))
        key = storage.upload.await_args.args[0].key
        storage.delete.assert_awaited_once_with(key)
        events.emit.assert_not_called()

    async def test_cleanup_failure_still_raises_the_db_error(self, handler, cvs, storage) -> None:
        cvs.save.side_effect = RuntimeError("DB is down")
        storage.delete.side_effect = RuntimeError("S3 is down too")
        with pytest.raises(RuntimeError, match="DB is down"):
            await handler.execute(CreateCvCommand("candidate-1", "t", upload()))

    async def test_uses_the_configured_size_limit(self, cvs, storage, events) -> None:
        handler = CreateCvHandler(cvs, storage, make_settings(cv_max_file_size=4), events)
        with pytest.raises(CvFileTooLargeException):
            await handler.execute(CreateCvCommand("candidate-1", "t", upload()))


class TestUpdateAndPublish:
    async def test_update_not_found(self, cvs) -> None:
        cvs.find_by_id.return_value = None
        with pytest.raises(CvNotFoundException):
            await UpdateCvHandler(cvs).execute(
                UpdateCvCommand("candidate-1", "cv-1", UpdateCvInput(title="x"))
            )

    async def test_update_by_someone_else(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        with pytest.raises(CvOwnershipException):
            await UpdateCvHandler(cvs).execute(
                UpdateCvCommand("other", "cv-1", UpdateCvInput(title="x"))
            )
        cvs.update.assert_not_called()

    async def test_update_trims_the_title(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        result = await UpdateCvHandler(cvs).execute(
            UpdateCvCommand("candidate-1", "cv-1", UpdateCvInput(title=" New "))
        )
        assert result.title == "New"

    async def test_update_without_a_title_keeps_it(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        result = await UpdateCvHandler(cvs).execute(
            UpdateCvCommand("candidate-1", "cv-1", UpdateCvInput())
        )
        assert result.title == "Backend CV"
        cvs.update.assert_awaited_once()

    async def test_update_with_a_null_title_is_refused(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        with pytest.raises(CvTitleRequiredException):
            await UpdateCvHandler(cvs).execute(
                UpdateCvCommand("candidate-1", "cv-1", UpdateCvInput(title=None))
            )

    async def test_publish_a_draft(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv(status=CvStatus.DRAFT)
        result = await PublishCvHandler(cvs).execute(PublishCvCommand("candidate-1", "cv-1"))
        assert result.status == "PUBLISHED"

    async def test_publish_an_already_published_cv(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        with pytest.raises(CvAlreadyPublishedException):
            await PublishCvHandler(cvs).execute(PublishCvCommand("candidate-1", "cv-1"))


class TestDeleteCvHandler:
    async def test_not_found(self, cvs) -> None:
        cvs.find_by_id.return_value = None
        with pytest.raises(CvNotFoundException):
            await DeleteCvHandler(cvs).execute(DeleteCvCommand("candidate-1", "cv-1"))

    async def test_someone_else(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        with pytest.raises(CvOwnershipException):
            await DeleteCvHandler(cvs).execute(DeleteCvCommand("other", "cv-1"))
        cvs.update.assert_not_called()

    async def test_refused_while_an_active_application_uses_it(self, cvs) -> None:
        cvs.find_by_id.return_value = make_cv()
        cvs.has_active_application_reference.return_value = True
        with pytest.raises(CvReferencedByActiveApplicationException):
            await DeleteCvHandler(cvs).execute(DeleteCvCommand("candidate-1", "cv-1"))
        cvs.update.assert_not_called()

    async def test_soft_deletes(self, cvs) -> None:
        cv = make_cv()
        cvs.find_by_id.return_value = cv
        await DeleteCvHandler(cvs).execute(DeleteCvCommand("candidate-1", "cv-1"))
        cvs.update.assert_awaited_once_with(cv)
        assert cv.is_deleted
        cvs.delete.assert_not_called()


class TestPurgeDeletedCvsHandler:
    async def test_nothing_to_purge(self, cvs, storage) -> None:
        cvs.find_soft_deleted_before.return_value = []
        await PurgeDeletedCvsHandler(cvs, storage).execute(PurgeDeletedCvsCommand())
        storage.delete.assert_not_called()
        cvs.delete.assert_not_called()

    async def test_uses_the_retention_cutoff(self, cvs, storage) -> None:
        cvs.find_soft_deleted_before.return_value = []
        await PurgeDeletedCvsHandler(cvs, storage).execute(PurgeDeletedCvsCommand())
        cutoff: datetime = cvs.find_soft_deleted_before.await_args.args[0]
        expected = utcnow() - timedelta(days=RETENTION_DAYS)
        assert abs((cutoff - expected).total_seconds()) < 5

    async def test_deletes_object_and_row(self, cvs, storage) -> None:
        cvs.find_soft_deleted_before.return_value = [
            make_cv(id="a", file_key="k-a"),
            make_cv(id="b", file_key="k-b"),
        ]
        await PurgeDeletedCvsHandler(cvs, storage).execute(PurgeDeletedCvsCommand())
        assert [c.args for c in storage.delete.await_args_list] == [("k-a",), ("k-b",)]
        assert [c.args for c in cvs.delete.await_args_list] == [("a",), ("b",)]

    async def test_row_is_purged_even_if_the_object_is_gone(self, cvs, storage) -> None:
        cvs.find_soft_deleted_before.return_value = [make_cv(id="a")]
        storage.delete.side_effect = RuntimeError("NoSuchKey")
        await PurgeDeletedCvsHandler(cvs, storage).execute(PurgeDeletedCvsCommand())
        cvs.delete.assert_awaited_once_with("a")

    async def test_one_failure_does_not_stop_the_rest(self, cvs, storage) -> None:
        cvs.find_soft_deleted_before.return_value = [make_cv(id="a"), make_cv(id="b")]
        cvs.delete.side_effect = [RuntimeError("row locked"), None]
        await PurgeDeletedCvsHandler(cvs, storage).execute(PurgeDeletedCvsCommand())
        assert [c.args for c in cvs.delete.await_args_list] == [("a",), ("b",)]


# ─── Queries ─────────────────────────────────────────────


@pytest.mark.parametrize("kind", ["get", "download"])
class TestReadAccess:
    @staticmethod
    async def run(kind: str, cvs: AsyncMock, storage: AsyncMock, requester: str) -> Any:
        if kind == "get":
            return await GetCvHandler(cvs).execute(GetCvQuery(requester, "cv-1"))
        return await DownloadCvHandler(cvs, storage).execute(DownloadCvQuery(requester, "cv-1"))

    async def test_not_found(self, kind, cvs, storage) -> None:
        cvs.find_by_id.return_value = None
        with pytest.raises(CvNotFoundException):
            await self.run(kind, cvs, storage, "candidate-1")

    async def test_owner(self, kind, cvs, storage) -> None:
        cvs.find_by_id.return_value = make_cv()
        await self.run(kind, cvs, storage, "candidate-1")
        cvs.has_recruiter_access.assert_not_called()

    async def test_other_candidate_is_denied(self, kind, cvs, storage) -> None:
        cvs.find_by_id.return_value = make_cv()
        with pytest.raises(CvDownloadAccessDeniedException):
            await self.run(kind, cvs, storage, "candidate-2")
        storage.get_download_url.assert_not_called()

    async def test_recruiter_with_an_application_chain(self, kind, cvs, storage) -> None:
        cvs.find_by_id.return_value = make_cv()
        cvs.has_recruiter_access.return_value = True
        await self.run(kind, cvs, storage, "recruiter-1")
        cvs.has_recruiter_access.assert_awaited_once_with("cv-1", "recruiter-1")


async def test_download_returns_a_signed_url_valid_for_five_minutes(cvs, storage) -> None:
    cvs.find_by_id.return_value = make_cv()
    result = await DownloadCvHandler(cvs, storage).execute(DownloadCvQuery("candidate-1", "cv-1"))
    storage.get_download_url.assert_awaited_once_with("cvs/candidate-1/2026/01/cv-1.pdf", "me.pdf")
    assert result.url == "https://signed.example/cv"
    assert abs((result.expires_at - utcnow()).total_seconds() - 300) < 5


async def test_list_my_cvs(cvs) -> None:
    cvs.find_all_by_user_id.return_value = [make_cv(id="a"), make_cv(id="b")]
    result = await ListMyCvsHandler(cvs).execute(ListMyCvsQuery("candidate-1"))
    assert [r.id for r in result] == ["a", "b"]
    assert list(result[0].model_dump(by_alias=True)) == [
        "id",
        "title",
        "originalName",
        "fileType",
        "mimeType",
        "fileSize",
        "status",
        "createdAt",
        "updatedAt",
        "userId",
    ]


# ─── Storage providers (S3 API through boto3) ────────────


class TestS3CompatibleStorage:
    async def test_signed_url_carries_the_download_file_name(self) -> None:
        provider = S3StorageProvider(
            make_settings(s3_region="ap-southeast-1", s3_bucket="cvs-bucket")
        )
        url = await provider.get_signed_url(
            "cvs/u/2026/01/x.pdf", expires_in_seconds=300, download_filename='my "best" cv.pdf'
        )
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        assert parts.path.endswith("/cvs/u/2026/01/x.pdf")
        assert query["response-content-disposition"] == ['attachment; filename="my best cv.pdf"']
        assert query["X-Amz-Expires"] == ["300"]

    async def test_path_style_endpoint(self) -> None:
        provider = S3StorageProvider(
            make_settings(
                s3_bucket="cvs-bucket",
                s3_endpoint="http://localhost:4566",
                s3_force_path_style=True,
            )
        )
        url = await provider.get_signed_url("a.pdf")
        assert url.startswith("http://localhost:4566/cvs-bucket/a.pdf?")
        assert parse_qs(urlsplit(url).query)["X-Amz-Expires"] == ["300"]

    async def test_supabase_uses_its_fixed_path_style_endpoint(self) -> None:
        provider = SupabaseStorageProvider(
            make_settings(
                storage_provider="supabase",
                supabase_project_ref="abc",
                supabase_s3_region="ap-southeast-1",
                supabase_s3_access_key="k",
                supabase_s3_secret_key="s",
                supabase_storage_bucket="cvs",
            )
        )
        url = await provider.get_signed_url("a.pdf")
        assert url.startswith("https://abc.storage.supabase.co/storage/v1/s3/cvs/a.pdf?")

    async def test_upload_failure_is_a_generic_500(self) -> None:
        provider = S3StorageProvider(make_settings())
        provider._client = MagicMock()  # type: ignore[misc]
        provider._client.put_object.side_effect = RuntimeError(
            "endpoint secret-host.internal unreachable"
        )
        with pytest.raises(HttpException) as error:
            await provider.upload_buffer(
                UploadBufferParams(key="k", content=b"x", mime_type="application/pdf")
            )
        assert (error.value.status_code, error.value.message) == (
            500,
            "Failed to upload file. Please try again later.",
        )

    async def test_delete_failures_are_swallowed(self) -> None:
        provider = S3StorageProvider(make_settings())
        provider._client = MagicMock()  # type: ignore[misc]
        provider._client.delete_object.side_effect = RuntimeError("gone")
        await provider.delete_by_key("k")

    async def test_download_buffer(self) -> None:
        provider = S3StorageProvider(make_settings())
        provider._client = MagicMock()  # type: ignore[misc]
        provider._client.get_object.return_value = {"Body": MagicMock(read=lambda: b"bytes")}
        assert await provider.download_buffer("k") == b"bytes"
        provider._client.get_object.side_effect = RuntimeError("boom")
        with pytest.raises(HttpException) as error:
            await provider.download_buffer("k")
        assert error.value.message == "Failed to read file. Please try again later."
