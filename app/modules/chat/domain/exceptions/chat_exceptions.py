from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)


class ConversationNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Conversation", id, "CHAT_CONVERSATION_NOT_FOUND")


class MessageNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Message", id, "CHAT_MESSAGE_NOT_FOUND")


class ChatApplicationNotFoundException(EntityNotFoundException):
    """The JobApplication a new conversation is started from."""

    def __init__(self, id: str | None = None) -> None:
        super().__init__("Application", id, "CHAT_APPLICATION_NOT_FOUND")


class ChatJobNotFoundException(EntityNotFoundException):
    """The Job the referenced application belongs to."""

    def __init__(self, id: str | None = None) -> None:
        super().__init__("Job", id, "CHAT_JOB_NOT_FOUND")


class ApplicationNotAcceptedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        # Code kept as-is (clients may match on it) even though the rule is no
        # longer "accepted" — see CHAT_ELIGIBLE_APPLICATION_STATUSES.
        super().__init__(
            "A conversation can only be started once the application has been shortlisted "
            "(SHORTLISTED, INTERVIEW, OFFER or HIRED)",
            "CHAT_APPLICATION_NOT_ACCEPTED",
        )


class SystemMessageNotDeletableException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("System messages cannot be deleted", "CHAT_SYSTEM_MESSAGE_NOT_DELETABLE")


class ConversationClosedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "This conversation is read-only because the application has ended",
            "CHAT_CONVERSATION_CLOSED",
        )


class NotConversationMemberException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("You are not a participant in this conversation", "CHAT_NOT_MEMBER")


class NotMessageSenderException(UnauthorizedDomainException):
    def __init__(self) -> None:
        super().__init__("Only the sender can modify this message", "CHAT_NOT_SENDER")


class SystemMessageNotAllowedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "System messages cannot be sent by a user", "CHAT_SYSTEM_MESSAGE_NOT_ALLOWED"
        )


class TooManyAttachmentsException(BusinessRuleViolationException):
    def __init__(self, max: int) -> None:
        super().__init__(
            f"A message can have at most {max} attachments", "CHAT_TOO_MANY_ATTACHMENTS"
        )


class InvalidAttachmentUrlException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Attachment fileUrl must point to a file uploaded through this app",
            "CHAT_INVALID_ATTACHMENT_URL",
        )


class EmptyMessageException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Message must have content or at least one attachment", "CHAT_EMPTY_MESSAGE"
        )


class CannotEditDeletedMessageException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Cannot edit a deleted message", "CHAT_EDIT_DELETED_MESSAGE")


class OnlyTextMessagesEditableException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Only text messages can be edited", "CHAT_ONLY_TEXT_EDITABLE")


class MessageContentEmptyException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Message content cannot be empty", "CHAT_MESSAGE_CONTENT_EMPTY")


class MessageAlreadyDeletedException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__("Message is already deleted", "CHAT_MESSAGE_ALREADY_DELETED")
