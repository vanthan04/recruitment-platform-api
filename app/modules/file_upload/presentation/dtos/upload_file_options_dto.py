from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import check, is_in
from app.modules.file_upload.domain.value_objects.upload_folder import UploadFolder

_FOLDERS = [folder.value for folder in UploadFolder]


class UploadFileOptionsDto(RequestDto):
    """The multipart text fields of ``POST /files/upload``. ``folder`` goes through
    validation (never a raw value) so it can't become an arbitrary storage-key
    prefix, and it picks the folder's MIME allowlist."""

    folder: UploadFolder = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("folder", mode="before")
    @classmethod
    def _folder(cls, v: Any) -> Any:
        return check(
            v,
            [
                (
                    is_in(_FOLDERS),
                    f"folder must be one of the following values: {', '.join(_FOLDERS)}",
                )
            ],
        )
