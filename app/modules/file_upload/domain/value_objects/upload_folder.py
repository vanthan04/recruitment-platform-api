"""Upload folders and their rules — port of upload-folder.vo.ts. The only
folders any client uploads to, enumerated so ``POST /files/upload`` can apply a
per-folder MIME allowlist and validate ``folder`` instead of taking a free-form
storage-key prefix."""

from __future__ import annotations

import re
import uuid
from enum import StrEnum


class UploadFolder(StrEnum):
    AVATARS = "avatars"
    COMPANY_LOGOS = "company-logos"
    CHAT_ATTACHMENTS = "chat-attachments"


_IMAGE_MIME_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")

_DOCUMENT_MIME_TYPES = (
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
)

# chat-attachments is the one folder that carries documents (résumés, offer
# letters, ...); avatars and company logos stay image-only.
ALLOWED_MIME_TYPES_BY_FOLDER: dict[UploadFolder, tuple[str, ...]] = {
    UploadFolder.AVATARS: _IMAGE_MIME_TYPES,
    UploadFolder.COMPANY_LOGOS: _IMAGE_MIME_TYPES,
    UploadFolder.CHAT_ATTACHMENTS: _IMAGE_MIME_TYPES + _DOCUMENT_MIME_TYPES,
}

# Folders whose objects must never be reachable by a plain URL: uploaded to a
# backend-generated key and only read back through a short-lived signed URL.
PRIVATE_UPLOAD_FOLDERS: frozenset[UploadFolder] = frozenset({UploadFolder.CHAT_ATTACHMENTS})

UUID_V4_WITH_EXT = r"[0-9a-fA-F-]{36}\.[A-Za-z0-9]+"


def is_private_upload_folder(folder: str) -> bool:
    return folder in {f.value for f in PRIVATE_UPLOAD_FOLDERS}


def is_private_upload_key(folder: UploadFolder, value: str) -> bool:
    """True if ``value`` is exactly the shape our own upload flow generates for
    ``folder`` — not an arbitrary string reaching into another folder."""
    return (
        isinstance(value, str)
        and re.fullmatch(rf"{re.escape(folder.value)}/{UUID_V4_WITH_EXT}", value) is not None
    )


def build_private_upload_key(folder: UploadFolder, file_extension: str) -> str:
    return f"{folder.value}/{uuid.uuid4()}{file_extension}"
