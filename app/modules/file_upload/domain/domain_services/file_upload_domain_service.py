"""The file signature ("magic bytes") each MIME type actually starts with,
whatever Content-Type the multipart request declared: that header is entirely
client-controlled (same approach as CvDomainService for CV uploads)."""

from __future__ import annotations

from typing import Protocol

from app.modules.file_upload.domain.exceptions.file_upload_exceptions import (
    InvalidFileTypeException,
)

_MAGIC_BYTES: dict[str, tuple[bytes, ...]] = {
    "image/png": (bytes.fromhex("89504E47"),),
    "image/jpeg": (bytes.fromhex("FFD8FF"),),
    "image/gif": (bytes.fromhex("474946"),),
    "application/pdf": (bytes.fromhex("25504446"),),
    "application/msword": (bytes.fromhex("D0CF11E0A1B11AE1"),),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": (
        bytes.fromhex("504B0304"),
        bytes.fromhex("504B0506"),
        bytes.fromhex("504B0708"),
    ),
}

# WebP is a RIFF container, so "RIFF" at offset 0 is not enough: "WEBP" must
# follow at offset 8.
_WEBP_RIFF_HEADER = b"RIFF"
_WEBP_MARKER = b"WEBP"


class UploadedFileLike(Protocol):
    @property
    def mime_type(self) -> str: ...

    @property
    def content(self) -> bytes: ...


class FileUploadDomainService:
    @staticmethod
    def validate_file_signature(file: UploadedFileLike) -> None:
        """Raises the same InvalidFileTypeException as the allowlist check, so a
        spoofed Content-Type is rejected exactly like a disallowed one. A type
        with no known signature passes (the allowlist already vetted it)."""
        content = file.content
        if file.mime_type == "image/webp":
            if not (
                len(content) >= 12
                and content[:4] == _WEBP_RIFF_HEADER
                and content[8:12] == _WEBP_MARKER
            ):
                raise InvalidFileTypeException(file.mime_type)
            return

        signatures = _MAGIC_BYTES.get(file.mime_type)
        if signatures is None:
            return
        if not any(content.startswith(signature) for signature in signatures):
            raise InvalidFileTypeException(file.mime_type)
