from __future__ import annotations

from enum import StrEnum


class MessageType(StrEnum):
    TEXT = "TEXT"
    IMAGE = "IMAGE"
    FILE = "FILE"
    SYSTEM = "SYSTEM"


# SYSTEM is reserved for server-generated lines, never a user-facing send.
USER_SENDABLE_MESSAGE_TYPES: tuple[MessageType, ...] = (
    MessageType.TEXT,
    MessageType.IMAGE,
    MessageType.FILE,
)
