"""Chat request DTOs (REST and WebSocket).

Body checks list the class-validator decorators of the NestJS DTOs bottom-up,
so a failed request reports the same messages in the same order (see
``common/validators/rules.py``). Nested attachment errors carry the
``attachments.<i>.`` prefix Nest's ValidationPipe adds.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import Field, ValidationError, field_validator

from app.common.dtos.base_dto import RequestDto
from app.common.validators.rules import (
    ConstraintError,
    check,
    enum_message,
    is_array,
    is_in,
    is_int,
    is_not_empty,
    is_string,
    is_uuid,
    max_length,
    optional,
    validation_messages,
)
from app.modules.chat.application.commands.create_message_command import (
    CreateMessageAttachmentInput,
)
from app.modules.chat.domain.value_objects.message_type import (
    USER_SENDABLE_MESSAGE_TYPES,
    MessageType,
)
from app.modules.file_upload.domain.value_objects.upload_folder import (
    UUID_V4_WITH_EXT,
    UploadFolder,
)

MAX_MESSAGE_CONTENT_LENGTH = 5000
MAX_ATTACHMENTS = 5

# Exactly what the upload flow generates for chat attachments — a storage key,
# never a client-supplied URL. CreateMessageHandler re-checks it.
_CHAT_ATTACHMENT_KEY = re.compile(rf"^{UploadFolder.CHAT_ATTACHMENTS.value}/{UUID_V4_WITH_EXT}$")


def _uuid_rules(field: str) -> list[tuple[Any, str]]:
    return [(is_not_empty, f"{field} should not be empty"), (is_uuid, f"{field} must be a UUID")]


def _required_text(field: str, max_len: int) -> list[tuple[Any, str]]:
    return [
        (max_length(max_len), f"{field} must be shorter than or equal to {max_len} characters"),
        (is_not_empty, f"{field} should not be empty"),
        (is_string, f"{field} must be a string"),
    ]


def _content_rules(field: str) -> list[tuple[Any, str]]:
    return [
        (
            max_length(MAX_MESSAGE_CONTENT_LENGTH),
            f"{field} must be shorter than or equal to {MAX_MESSAGE_CONTENT_LENGTH} characters",
        ),
        (is_string, f"{field} must be a string"),
    ]


def _message_type(value: Any) -> Any:
    return optional(
        value,
        [
            (
                is_in([t.value for t in USER_SENDABLE_MESSAGE_TYPES]),
                enum_message("messageType", [t.value for t in USER_SENDABLE_MESSAGE_TYPES]),
            )
        ],
    )


class MessageAttachmentInputDto(RequestDto):
    file_name: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    file_key: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    mime_type: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    file_size: int = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("file_name", mode="before")
    @classmethod
    def _file_name(cls, v: Any) -> Any:
        return check(v, _required_text("fileName", 255))

    @field_validator("file_key", mode="before")
    @classmethod
    def _file_key(cls, v: Any) -> Any:
        return check(
            v,
            [
                (is_not_empty, "fileKey should not be empty"),
                (
                    lambda x: isinstance(x, str) and bool(_CHAT_ATTACHMENT_KEY.match(x)),
                    "fileKey must be a storage key returned by the upload endpoint",
                ),
            ],
        )

    @field_validator("mime_type", mode="before")
    @classmethod
    def _mime_type(cls, v: Any) -> Any:
        return check(v, _required_text("mimeType", 255))

    @field_validator("file_size", mode="before")
    @classmethod
    def _file_size(cls, v: Any) -> Any:
        return check(
            v,
            [
                (
                    lambda x: isinstance(x, int | float) and not isinstance(x, bool) and x > 0,
                    "fileSize must be a positive number",
                ),
                (is_int, "fileSize must be an integer number"),
            ],
        )

    def to_input(self) -> CreateMessageAttachmentInput:
        return CreateMessageAttachmentInput(
            file_name=self.file_name,
            file_key=self.file_key,
            mime_type=self.mime_type,
            file_size=int(self.file_size),
        )


def _attachments(value: Any) -> Any:
    """``@IsArray @ArrayMaxSize(5) @ValidateNested({ each: true }) @IsOptional``."""
    if value is None:
        return None
    own = [
        message
        for predicate, message in (
            (
                lambda x: isinstance(x, list) and len(x) <= MAX_ATTACHMENTS,
                f"attachments must contain no more than {MAX_ATTACHMENTS} elements",
            ),
            (is_array, "attachments must be an array"),
        )
        if not predicate(value)
    ]
    nested: list[str] = []
    parsed: list[MessageAttachmentInputDto] = []
    for index, item in enumerate(value if isinstance(value, list) else []):
        if not isinstance(item, dict):
            nested.append(
                f"attachments.{index}.nested property attachments must be either object or array"
            )
            continue
        try:
            parsed.append(MessageAttachmentInputDto.model_validate(item))
        except ValidationError as error:
            nested.extend(f"attachments.{index}.{m}" for m in validation_messages(error))
    if own or nested:
        # Only the property's own constraints count over WebSocket (class-validator's
        # top-level `constraints`); REST reports the nested ones as well.
        raise ConstraintError(own + nested, ws_messages=own)
    return parsed


class CreateConversationDto(RequestDto):
    application_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("application_id", mode="before")
    @classmethod
    def _application_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("applicationId"))


class CreateMessageDto(RequestDto):
    content: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    message_type: MessageType | None = None
    client_message_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    attachments: list[MessageAttachmentInputDto] | None = None

    @field_validator("content", mode="before")
    @classmethod
    def _content(cls, v: Any) -> Any:
        return check(v, _content_rules("content"))

    @field_validator("message_type", mode="before")
    @classmethod
    def _message_type(cls, v: Any) -> Any:
        return _message_type(v)

    @field_validator("client_message_id", mode="before")
    @classmethod
    def _client_message_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("clientMessageId"))

    @field_validator("attachments", mode="before")
    @classmethod
    def _attachments(cls, v: Any) -> Any:
        return _attachments(v)

    def attachment_inputs(self) -> list[CreateMessageAttachmentInput]:
        return [a.to_input() for a in self.attachments or []]


class EditMessageDto(RequestDto):
    content: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("content", mode="before")
    @classmethod
    def _content(cls, v: Any) -> Any:
        return check(v, _required_text("content", MAX_MESSAGE_CONTENT_LENGTH))


class ListMessagesDto(RequestDto):
    cursor: str | None = None
    limit: int = Field(30, ge=1, le=100)

    @field_validator("cursor", mode="before")
    @classmethod
    def _cursor(cls, v: Any) -> Any:
        return optional(v, [(is_uuid, "cursor must be a UUID")])


# ─── WebSocket payloads ─────────────────────────────────────


class ConversationIdWsDto(RequestDto):
    """Every WS event that targets one conversation carries at least this."""

    conversation_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("conversation_id", mode="before")
    @classmethod
    def _conversation_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("conversationId"))


class SendMessageWsDto(RequestDto):
    """Mirrors CreateMessageDto — the WS transport gets no less validation than REST.

    Field order follows class-validator's for the Nest subclass: its own
    properties first, the inherited ``conversationId`` last.
    """

    client_message_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    content: str = Field(default=None, validate_default=True)  # type: ignore[assignment]
    message_type: MessageType | None = None
    attachments: list[MessageAttachmentInputDto] | None = None
    conversation_id: str = Field(default=None, validate_default=True)  # type: ignore[assignment]

    @field_validator("client_message_id", mode="before")
    @classmethod
    def _client_message_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("clientMessageId"))

    @field_validator("content", mode="before")
    @classmethod
    def _content(cls, v: Any) -> Any:
        return check(v, _content_rules("content"))

    @field_validator("message_type", mode="before")
    @classmethod
    def _message_type(cls, v: Any) -> Any:
        return _message_type(v)

    @field_validator("attachments", mode="before")
    @classmethod
    def _attachments(cls, v: Any) -> Any:
        return _attachments(v)

    @field_validator("conversation_id", mode="before")
    @classmethod
    def _conversation_id(cls, v: Any) -> Any:
        return check(v, _uuid_rules("conversationId"))

    def attachment_inputs(self) -> list[CreateMessageAttachmentInput]:
        return [a.to_input() for a in self.attachments or []]
