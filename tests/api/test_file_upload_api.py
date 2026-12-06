"""HTTP contract of POST /files/upload (storage is the conftest's mock)."""

from __future__ import annotations

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.common.config.settings import Settings
from app.common.enums.user_role import UserRole

from .conftest import SETTINGS, Mocks, bearer

URL = "/api/v1/files/upload"
PNG = bytes.fromhex("89504e470d0a1a0a") + b"rest-of-image"
PDF = b"%PDF-1.4 rest"
MAX = 64
UUID = "[0-9a-f-]{36}"


@pytest.fixture(autouse=True)
def small_limit(client: TestClient) -> None:
    client.app.state.container.override(  # type: ignore[attr-defined]
        Settings, SETTINGS.model_copy(update={"generic_upload_max_file_size": MAX})
    )


def upload(
    client: TestClient,
    *,
    folder: str | None = "avatars",
    files: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    fields = dict(data or {})
    if folder is not None:
        fields["folder"] = folder
    return client.post(
        URL,
        data=fields,
        files=files if files is not None else {"file": ("me.png", PNG, "image/png")},
        headers=bearer() if headers is None else headers,
    )


def test_a_public_folder_returns_the_storage_url(client: TestClient, mocks: Mocks) -> None:
    mocks.storage.upload.return_value = "https://my-bucket.s3.ap-southeast-1.amazonaws.com/x.png"
    response = upload(client)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Upload file thành công"
    assert body["data"] == {"url": "https://my-bucket.s3.ap-southeast-1.amazonaws.com/x.png"}
    file, folder = mocks.storage.upload.call_args.args
    assert (file.original_name, file.mime_type, file.content, folder) == (
        "me.png",
        "image/png",
        PNG,
        "avatars",
    )


def test_company_logos_are_public_too(client: TestClient, mocks: Mocks) -> None:
    mocks.storage.upload.return_value = "https://cdn/x.png"
    response = upload(client, folder="company-logos", headers=bearer("c", UserRole.CANDIDATE))
    assert response.status_code == 201
    assert mocks.storage.upload.call_args.args[1] == "company-logos"


def test_a_chat_attachment_is_private_and_returns_a_key(client: TestClient, mocks: Mocks) -> None:
    response = upload(
        client,
        folder="chat-attachments",
        files={"file": ("offer.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert list(data) == ["key"]
    assert re.fullmatch(rf"chat-attachments/{UUID}\.pdf", data["key"])
    mocks.storage.upload.assert_not_called()
    (params,) = mocks.storage.upload_buffer.call_args.args
    assert (params.key, params.content, params.mime_type) == (data["key"], PDF, "application/pdf")


def test_avatars_are_image_only(client: TestClient, mocks: Mocks) -> None:
    response = upload(client, files={"file": ("cv.pdf", PDF, "application/pdf")})
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "FILE_UPLOAD_INVALID_TYPE"
    assert body["message"] == 'File type "application/pdf" is not allowed'
    mocks.storage.upload.assert_not_called()


def test_a_spoofed_content_type_is_refused(client: TestClient, mocks: Mocks) -> None:
    response = upload(client, files={"file": ("x.png", b"MZ\x90\x00", "image/png")})
    assert response.status_code == 400
    assert response.json()["code"] == "FILE_UPLOAD_INVALID_TYPE"


def test_without_a_file(client: TestClient, mocks: Mocks) -> None:
    response = client.post(URL, data={"folder": "avatars"}, headers=bearer())
    assert response.status_code == 400
    body = response.json()
    assert (body["code"], body["message"]) == ("FILE_UPLOAD_MISSING_FILE", "No file was provided")


def test_a_json_body_without_a_file(client: TestClient) -> None:
    response = client.post(URL, json={"folder": "avatars"}, headers=bearer())
    assert response.status_code == 400
    assert response.json()["code"] == "FILE_UPLOAD_MISSING_FILE"


@pytest.mark.parametrize("folder", [None, "cvs", "../avatars"])
def test_validates_the_folder_before_the_file(client: TestClient, folder: str | None) -> None:
    response = upload(client, folder=folder, files={})
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == (
        "folder must be one of the following values: avatars, company-logos, chat-attachments"
    )


def test_rejects_unknown_fields(client: TestClient) -> None:
    response = upload(client, data={"key": "avatars/evil.png"})
    assert response.status_code == 400
    assert response.json()["message"] == "property key should not exist"


def test_a_file_under_another_field_name(client: TestClient) -> None:
    response = upload(client, files={"avatar": ("me.png", PNG, "image/png")})
    assert response.status_code == 400
    assert response.json()["message"] == "Unexpected field"


def test_two_files(client: TestClient) -> None:
    response = client.post(
        URL,
        data={"folder": "avatars"},
        files=[("file", ("a.png", PNG, "image/png")), ("file", ("b.png", PNG, "image/png"))],
        headers=bearer(),
    )
    assert response.status_code == 400
    assert response.json()["message"] == "Unexpected field"


def test_a_file_over_the_limit_is_413(client: TestClient, mocks: Mocks) -> None:
    big = PNG + b"x" * (MAX - len(PNG) + 1)
    response = upload(client, files={"file": ("big.png", big, "image/png")})
    assert response.status_code == 413
    assert response.json()["message"] == "File too large"
    mocks.storage.upload.assert_not_called()


def test_a_file_at_exactly_the_limit_is_accepted(client: TestClient, mocks: Mocks) -> None:
    mocks.storage.upload.return_value = "https://cdn/x.png"
    exact = PNG + b"x" * (MAX - len(PNG))
    response = upload(client, files={"file": ("ok.png", exact, "image/png")})
    assert response.status_code == 201


def test_needs_authentication(client: TestClient) -> None:
    assert upload(client, headers={}).status_code == 401


def test_a_storage_failure_is_a_masked_500(client: TestClient, mocks: Mocks) -> None:
    from app.common.exceptions.http_exception import HttpException

    mocks.storage.upload.side_effect = HttpException(
        500, "Failed to upload file. Please try again later."
    )
    response = upload(client)
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_SERVER_ERROR"
