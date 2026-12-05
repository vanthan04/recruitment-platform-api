"""Turns chat attachments' private storage keys into short-lived signed URLs.

Chat attachments are stored under a private key, never a public URL. A signed
URL embeds an expiry and a message is read again long after it, so only the key
is persisted and every read (REST or WS) re-signs it. A ``file_url`` that is
already a full URL (an attachment from before private uploads) is left as is.
"""

from __future__ import annotations

import asyncio

from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from app.modules.file_upload.domain.value_objects.upload_folder import (
    UploadFolder,
    is_private_upload_key,
)

# Attachments are read many times over a conversation's lifetime; each read
# re-resolves the key, so this only needs to outlive one page render.
ATTACHMENT_URL_EXPIRY_SECONDS = 300


class MessageAttachmentUrlResolver:
    def __init__(self, file_storage: IFileStorageProvider) -> None:
        self._storage = file_storage

    async def resolve(self, dto: MessageResponseDto) -> MessageResponseDto:
        if not dto.attachments:
            return dto

        async def sign(attachment) -> None:  # type: ignore[no-untyped-def]
            if is_private_upload_key(UploadFolder.CHAT_ATTACHMENTS, attachment.file_url):
                attachment.file_url = await self._storage.get_signed_url(
                    attachment.file_url,
                    expires_in_seconds=ATTACHMENT_URL_EXPIRY_SECONDS,
                    download_filename=attachment.file_name,
                )

        await asyncio.gather(*(sign(a) for a in dto.attachments))
        return dto

    async def resolve_many(self, dtos: list[MessageResponseDto]) -> list[MessageResponseDto]:
        await asyncio.gather(*(self.resolve(dto) for dto in dtos))
        return dtos

    async def resolve_nullable(self, dto: MessageResponseDto | None) -> MessageResponseDto | None:
        return await self.resolve(dto) if dto else None
