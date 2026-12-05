"""Reads the ``POST /cvs`` multipart body the way Multer's
``FileInterceptor('file')`` did, before the DTO is validated:

- one file part named ``file``; any other file part is 400 "Unexpected field";
- a file over ``CV_MAX_FILE_SIZE`` + 1 KiB is 413 "File too large" (the 1 KiB
  covers multipart framing, so a file at exactly the limit reaches the precise
  check in CvDomainService and gets its CV_FILE_TOO_LARGE error instead);
- the text parts become the DTO, with the usual whitelist/validation errors.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app.common.exceptions.http_exception import HttpException
from app.modules.cv.domain.domain_services.cv_domain_service import UploadedCvFile
from app.modules.cv.presentation.dtos.cv_dtos import CreateCvDto

FILE_FIELD = "file"
MULTIPART_OVERHEAD_BYTES = 1024


async def read_create_cv_request(
    request: Request, max_file_size_bytes: int
) -> tuple[CreateCvDto, UploadedCvFile | None]:
    content_type = request.headers.get("content-type", "")
    fields: dict[str, Any] = {}
    uploaded: UploadedCvFile | None = None

    if content_type.startswith(("multipart/form-data", "application/x-www-form-urlencoded")):
        async with request.form() as form:
            files = [
                (name, value) for name, value in form.multi_items() if isinstance(value, UploadFile)
            ]
            if any(name != FILE_FIELD for name, _ in files) or len(files) > 1:
                raise HttpException(400, "Unexpected field")
            for name, value in form.multi_items():
                if not isinstance(value, UploadFile):
                    _add_field(fields, name, value)
            if files:
                uploaded = await _read_file(files[0][1], max_file_size_bytes)
    elif content_type.startswith("application/json"):
        try:
            body = await request.json()
        except ValueError:
            raise RequestValidationError(
                [{"type": "json_invalid", "loc": ("body",), "msg": "JSON decode error"}]
            ) from None
        if isinstance(body, dict):
            fields = body

    try:
        dto = CreateCvDto.model_validate(fields)
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from None
    return dto, uploaded


def _add_field(fields: dict[str, Any], name: str, value: str) -> None:
    # A repeated text field becomes an array, as body-parser/Multer did (and
    # then fails the "must be a string" check).
    if name in fields:
        existing = fields[name]
        fields[name] = [*existing, value] if isinstance(existing, list) else [existing, value]
    else:
        fields[name] = value


async def _read_file(upload: UploadFile, max_file_size_bytes: int) -> UploadedCvFile:
    if (upload.size or 0) > max_file_size_bytes + MULTIPART_OVERHEAD_BYTES:
        raise HttpException(413, "File too large")
    content = await upload.read()
    return UploadedCvFile(
        original_name=upload.filename or "",
        mime_type=upload.content_type or "application/octet-stream",
        size=len(content),
        content=content,
    )
