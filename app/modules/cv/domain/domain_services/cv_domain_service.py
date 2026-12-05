from __future__ import annotations

from dataclasses import dataclass

from app.modules.cv.domain.exceptions.cv_exceptions import (
    CvFileRequiredException,
    CvFileTooLargeException,
    CvInvalidFileTypeException,
)
from app.modules.cv.domain.value_objects.cv_file_type import CV_ALLOWED_MIME_TYPES, CvFileType


@dataclass(frozen=True, kw_only=True)
class UploadedCvFile:
    original_name: str
    mime_type: str
    size: int
    content: bytes


# The file signature ("magic bytes") each allowed type actually starts with,
# whatever Content-Type the multipart request declared. A .docx is a zip
# container: this cannot tell it from another zip-based format renamed to
# .docx, but it rejects the case it exists for: an arbitrary binary (an
# executable, a macro payload, a renamed script) behind a spoofed Content-Type.
_MAGIC_BYTES: dict[CvFileType, tuple[bytes, ...]] = {
    CvFileType.PDF: (bytes.fromhex("25504446"),),  # "%PDF"
    CvFileType.DOC: (bytes.fromhex("D0CF11E0A1B11AE1"),),  # OLE compound file
    CvFileType.DOCX: (
        bytes.fromhex("504B0304"),
        bytes.fromhex("504B0506"),
        bytes.fromhex("504B0708"),
    ),
}


class CvDomainService:
    @staticmethod
    def validate_uploaded_file(file: UploadedCvFile | None, max_file_size_bytes: int) -> CvFileType:
        """Validate an uploaded CV's type and size and resolve its CvFileType.

        The declared MIME type only picks which type is *claimed*; the file's
        actual byte signature must agree, since Content-Type is entirely
        client-controlled."""
        if file is None or not file.content or file.size == 0:
            raise CvFileRequiredException()

        file_type = CV_ALLOWED_MIME_TYPES.get(file.mime_type)
        if file_type is None or not _matches_signature(file.content, file_type):
            raise CvInvalidFileTypeException(file.mime_type)

        if file.size > max_file_size_bytes:
            raise CvFileTooLargeException(file.size, max_file_size_bytes)

        return file_type


def _matches_signature(content: bytes, file_type: CvFileType) -> bool:
    return any(content.startswith(signature) for signature in _MAGIC_BYTES[file_type])
