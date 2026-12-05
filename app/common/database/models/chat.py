"""conversations / conversation_members / messages / message_attachments."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.database.database import Base
from app.common.database.types import Timestamp, pg_enum
from app.common.utils.time import utcnow


class ConversationStatusColumn(StrEnum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class MessageTypeColumn(StrEnum):
    TEXT = "TEXT"
    IMAGE = "IMAGE"
    FILE = "FILE"
    SYSTEM = "SYSTEM"


class ChatParticipantRoleColumn(StrEnum):
    CANDIDATE = "CANDIDATE"
    RECRUITER = "RECRUITER"


class ConversationModel(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[ConversationStatusColumn] = mapped_column(
        pg_enum(ConversationStatusColumn, "ConversationStatus"),
        default=ConversationStatusColumn.ACTIVE,
    )
    last_message_at: Mapped[datetime | None] = mapped_column("lastMessageAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    job_id: Mapped[str] = mapped_column("jobId", Text, ForeignKey("jobs.id", ondelete="CASCADE"))
    application_id: Mapped[str] = mapped_column(
        "applicationId",
        Text,
        ForeignKey("job_applications.id", ondelete="CASCADE"),
        unique=True,
    )
    candidate_id: Mapped[str] = mapped_column(
        "candidateId", Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    recruiter_id: Mapped[str] = mapped_column(
        "recruiterId", Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    members: Mapped[list[ConversationMemberModel]] = relationship(lazy="raise")


class ConversationMemberModel(Base):
    __tablename__ = "conversation_members"
    __table_args__ = (UniqueConstraint("conversationId", "userId"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        "conversationId", Text, ForeignKey("conversations.id", ondelete="CASCADE")
    )
    user_id: Mapped[str] = mapped_column(
        "userId", Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[ChatParticipantRoleColumn] = mapped_column(
        pg_enum(ChatParticipantRoleColumn, "ChatParticipantRole")
    )
    joined_at: Mapped[datetime] = mapped_column("joinedAt", Timestamp, default=utcnow)
    last_read_at: Mapped[datetime | None] = mapped_column("lastReadAt", Timestamp)


class MessageModel(Base):
    __tablename__ = "messages"
    __table_args__ = (UniqueConstraint("conversationId", "clientMessageId"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        "conversationId", Text, ForeignKey("conversations.id", ondelete="CASCADE")
    )
    sender_id: Mapped[str] = mapped_column(
        "senderId", Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str] = mapped_column(Text)
    message_type: Mapped[MessageTypeColumn] = mapped_column(
        "messageType", pg_enum(MessageTypeColumn, "MessageType"), default=MessageTypeColumn.TEXT
    )
    client_message_id: Mapped[str] = mapped_column("clientMessageId", Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        "updatedAt", Timestamp, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column("deletedAt", Timestamp)

    attachments: Mapped[list[MessageAttachmentModel]] = relationship(lazy="raise")


class MessageAttachmentModel(Base):
    __tablename__ = "message_attachments"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    message_id: Mapped[str] = mapped_column(
        "messageId", Text, ForeignKey("messages.id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column("fileName", Text)
    file_url: Mapped[str] = mapped_column("fileUrl", Text)
    mime_type: Mapped[str] = mapped_column("mimeType", Text)
    file_size: Mapped[int] = mapped_column("fileSize", Integer)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, default=utcnow)
