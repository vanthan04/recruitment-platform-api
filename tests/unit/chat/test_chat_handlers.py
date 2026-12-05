"""Port of the NestJS chat command/query handler specs."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from app.common.events.event_bus import EventBus
from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
    UnauthorizedDomainException,
)
from app.modules.chat.application.commands.create_conversation_command import (
    CreateConversationCommand,
    CreateConversationHandler,
)
from app.modules.chat.application.commands.create_message_command import (
    CreateMessageAttachmentInput,
    CreateMessageCommand,
    CreateMessageHandler,
)
from app.modules.chat.application.commands.create_system_message_command import (
    CreateSystemMessageCommand,
    CreateSystemMessageHandler,
)
from app.modules.chat.application.commands.delete_message_command import (
    DeleteMessageCommand,
    DeleteMessageHandler,
)
from app.modules.chat.application.commands.edit_message_command import (
    EditMessageCommand,
    EditMessageHandler,
)
from app.modules.chat.application.commands.mark_conversation_read_command import (
    MarkConversationReadCommand,
    MarkConversationReadHandler,
)
from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.application.ports.job_lookup_port import (
    ChatJobLookupResult,
    IChatJobLookupPort,
)
from app.modules.chat.application.ports.user_lookup_port import (
    ChatUserLookupResult,
    IChatUserLookupPort,
)
from app.modules.chat.application.queries.get_unread_message_count_query import (
    GetUnreadMessageCountHandler,
    GetUnreadMessageCountQuery,
)
from app.modules.chat.application.queries.list_my_conversations_query import (
    ListMyConversationsHandler,
    ListMyConversationsQuery,
)
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.domain.entities.conversation_member import ConversationMember
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.entities.message_attachment import MessageAttachment
from app.modules.chat.domain.exceptions.chat_exceptions import (
    CannotEditDeletedMessageException,
    ChatApplicationNotFoundException,
    ConversationClosedException,
    ConversationNotFoundException,
    InvalidAttachmentUrlException,
    MessageAlreadyDeletedException,
    MessageNotFoundException,
    NotConversationMemberException,
    NotMessageSenderException,
    SystemMessageNotDeletableException,
)
from app.modules.chat.domain.repositories.conversation_repository import (
    ConversationListRow,
    FindOrCreateConversationResult,
    IConversationRepository,
    PaginatedConversationRows,
)
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.domain.value_objects.chat_participant_role import ChatParticipantRole
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_deleted_event import MESSAGE_DELETED_EVENT
from app.modules.chat.infrastructure.events.message_sent_event import MESSAGE_SENT_EVENT
from app.modules.chat.infrastructure.events.message_updated_event import MESSAGE_UPDATED_EVENT
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from tests.unit.chat.helpers import make_application, make_conversation, make_message

ATTACHMENT_KEY = "chat-attachments/2f6e6b2a-1234-4a1b-9c3d-abcdef123456.pdf"
SIGNED_URL = "https://signed.example/x"


async def _echo(message: Message) -> Message:
    return message


@pytest.fixture
def conversations() -> AsyncMock:
    repo = create_autospec(IConversationRepository, instance=True)
    repo.find_by_id.return_value = make_conversation()
    repo.find_membership.return_value = None
    return repo


@pytest.fixture
def messages() -> AsyncMock:
    repo = create_autospec(IMessageRepository, instance=True)
    repo.find_by_client_message_id.return_value = None
    repo.find_last_message.return_value = None
    repo.find_last_messages.return_value = {}
    repo.count_unread_for_conversations.return_value = {}
    repo.update.side_effect = _echo
    return repo


@pytest.fixture
def applications() -> AsyncMock:
    port = create_autospec(IChatApplicationLookupPort, instance=True)
    port.find_by_id.return_value = make_application("INTERVIEW")
    return port


@pytest.fixture
def jobs() -> AsyncMock:
    port = create_autospec(IChatJobLookupPort, instance=True)
    port.find_by_id.return_value = ChatJobLookupResult(
        id="job-1", title="Backend Developer", posted_by_id="recruiter-1", company_id="company-1"
    )
    return port


@pytest.fixture
def users() -> AsyncMock:
    port = create_autospec(IChatUserLookupPort, instance=True)
    port.find_by_id.return_value = ChatUserLookupResult(
        id="candidate-1", full_name="Candidate One", avatar_url=None, role="CANDIDATE"
    )
    return port


@pytest.fixture
def storage() -> AsyncMock:
    provider = create_autospec(IFileStorageProvider, instance=True)
    provider.get_signed_url.return_value = SIGNED_URL
    return provider


@pytest.fixture
def events() -> MagicMock:
    return create_autospec(EventBus, instance=True)


# ─── CreateConversation ──────────────────────────────────────


class TestCreateConversation:
    @pytest.fixture
    def handler(self, conversations, messages, applications, jobs, users, storage):  # type: ignore[no-untyped-def]
        return CreateConversationHandler(
            conversations,
            messages,
            applications,
            jobs,
            users,
            MessageAttachmentUrlResolver(storage),
        )

    @staticmethod
    def command() -> CreateConversationCommand:
        return CreateConversationCommand("recruiter-1", "app-1")

    async def test_missing_application(self, handler, applications) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = None
        with pytest.raises(EntityNotFoundException):
            await handler.execute(self.command())

    @pytest.mark.parametrize("status", ["APPLIED", "SCREENING", "REJECTED", "WITHDRAWN"])
    async def test_refuses_a_not_yet_shortlisted_or_ended_application(
        self, handler, applications, conversations, status: str
    ) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = make_application(status)
        with pytest.raises(BusinessRuleViolationException):
            await handler.execute(self.command())
        conversations.find_or_create_for_application.assert_not_called()

    @pytest.mark.parametrize("status", ["SHORTLISTED", "INTERVIEW", "OFFER", "HIRED"])
    async def test_opens_a_conversation(
        self, handler, applications, conversations, status: str
    ) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = make_application(status)
        conversations.find_or_create_for_application.return_value = FindOrCreateConversationResult(
            conversation=make_conversation(), created=True
        )

        result = await handler.execute(self.command())

        assert result.id == "conv-1"
        assert result.application_status == status
        _, members = conversations.find_or_create_for_application.await_args.args
        assert {(m.user_id, m.role) for m in members} == {
            ("candidate-1", ChatParticipantRole.CANDIDATE),
            ("recruiter-1", ChatParticipantRole.RECRUITER),
        }

    async def test_refuses_someone_other_than_the_job_owner(self, handler, jobs) -> None:  # type: ignore[no-untyped-def]
        jobs.find_by_id.return_value = ChatJobLookupResult(
            id="job-1", title="T", posted_by_id="someone-else", company_id="c"
        )
        with pytest.raises(UnauthorizedDomainException):
            await handler.execute(self.command())

    async def test_is_idempotent(self, handler, conversations) -> None:  # type: ignore[no-untyped-def]
        conversations.find_or_create_for_application.return_value = FindOrCreateConversationResult(
            conversation=make_conversation(), created=False
        )

        result = await handler.execute(self.command())

        assert result.id == "conv-1"
        conversations.find_or_create_for_application.assert_awaited_once()


# ─── CreateMessage ───────────────────────────────────────────


class TestCreateMessage:
    @pytest.fixture
    def handler(self, conversations, messages, jobs, events, storage, applications):  # type: ignore[no-untyped-def]
        return CreateMessageHandler(
            conversations,
            messages,
            jobs,
            events,
            MessageAttachmentUrlResolver(storage),
            applications,
        )

    @staticmethod
    def command(**overrides) -> CreateMessageCommand:  # type: ignore[no-untyped-def]
        fields = {
            "sender_id": "candidate-1",
            "conversation_id": "conv-1",
            "client_message_id": "c-1",
            "content": "hi",
            "message_type": MessageType.TEXT,
            "attachments": [],
        }
        fields.update(overrides)
        return CreateMessageCommand(**fields)

    @pytest.mark.parametrize("status", ["REJECTED", "WITHDRAWN"])
    async def test_refuses_once_the_application_ended(
        self, handler, applications, messages, events, status: str
    ) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = make_application(status)
        with pytest.raises(ConversationClosedException):
            await handler.execute(self.command())
        messages.create_and_touch_conversation.assert_not_called()
        events.emit.assert_not_called()

    async def test_still_allows_sending_when_hired(self, handler, applications, messages) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = make_application("HIRED")
        messages.create_and_touch_conversation.return_value = make_message()
        assert (await handler.execute(self.command())).id == "msg-1"

    async def test_no_write_when_the_application_is_missing(
        self, handler, applications, messages
    ) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = None
        with pytest.raises(ChatApplicationNotFoundException):
            await handler.execute(self.command())
        messages.create_and_touch_conversation.assert_not_called()

    async def test_replays_an_already_sent_message_after_the_application_ended(
        self, handler, applications, messages
    ) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_client_message_id.return_value = make_message()
        applications.find_by_id.return_value = make_application("REJECTED")
        assert (await handler.execute(self.command())).id == "msg-1"

    async def test_missing_conversation(self, handler, conversations) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_id.return_value = None
        with pytest.raises(EntityNotFoundException):
            await handler.execute(self.command())

    async def test_refuses_a_non_member(self, handler) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(UnauthorizedDomainException):
            await handler.execute(self.command(sender_id="stranger"))

    async def test_duplicate_client_message_id_returns_the_existing_message(
        self, handler, messages
    ) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_client_message_id.return_value = make_message()
        result = await handler.execute(self.command())
        assert result.id == "msg-1"
        messages.create_and_touch_conversation.assert_not_called()

    async def test_rejects_a_client_sent_system_message(self, handler) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(BusinessRuleViolationException):
            await handler.execute(self.command(message_type=MessageType.SYSTEM))

    async def test_rejects_an_empty_message_without_attachments(self, handler) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(BusinessRuleViolationException):
            await handler.execute(self.command(content="   "))

    async def test_rejects_an_attachment_key_not_from_our_upload_flow(
        self, handler, messages
    ) -> None:  # type: ignore[no-untyped-def]
        attachment = CreateMessageAttachmentInput(
            file_name="track.png",
            file_key="https://attacker.example/track.png",
            mime_type="image/png",
            file_size=1,
        )
        with pytest.raises(InvalidAttachmentUrlException):
            await handler.execute(self.command(content="", attachments=[attachment]))
        messages.create_and_touch_conversation.assert_not_called()

    async def test_persists_and_emits_message_sent(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        messages.create_and_touch_conversation.return_value = make_message()

        result = await handler.execute(self.command())

        assert result.id == "msg-1"
        saved: Message = messages.create_and_touch_conversation.await_args.args[0]
        assert (saved.conversation_id, saved.client_message_id) == ("conv-1", "c-1")
        name, event = events.emit.call_args.args
        assert name == MESSAGE_SENT_EVENT
        assert (event.message_id, event.recipient_id, event.sender_id) == (
            "msg-1",
            "recruiter-1",
            "candidate-1",
        )
        assert event.job_title == "Backend Developer"

    async def test_signs_a_valid_attachment_key_in_the_response(
        self, handler, messages, storage
    ) -> None:  # type: ignore[no-untyped-def]
        messages.create_and_touch_conversation.return_value = make_message(
            content="",
            attachments=[
                MessageAttachment(
                    id="att-1",
                    message_id="msg-1",
                    file_name="resume.pdf",
                    file_url=ATTACHMENT_KEY,
                    mime_type="application/pdf",
                    file_size=1024,
                )
            ],
        )

        result = await handler.execute(
            self.command(
                content="",
                attachments=[
                    CreateMessageAttachmentInput(
                        file_name="resume.pdf",
                        file_key=ATTACHMENT_KEY,
                        mime_type="application/pdf",
                        file_size=1024,
                    )
                ],
            )
        )

        storage.get_signed_url.assert_awaited_once()
        assert storage.get_signed_url.await_args.args[0] == ATTACHMENT_KEY
        assert storage.get_signed_url.await_args.kwargs["download_filename"] == "resume.pdf"
        assert result.attachments[0].file_url == SIGNED_URL


# ─── CreateSystemMessage ─────────────────────────────────────


class TestCreateSystemMessage:
    CONTENT = 'Đơn ứng tuyển đã chuyển sang trạng thái "Phỏng vấn".'
    KEY = "system:application-status:app-1:INTERVIEW"

    @pytest.fixture
    def handler(self, conversations, messages, jobs, events):  # type: ignore[no-untyped-def]
        messages.create_and_touch_conversation.side_effect = _echo
        jobs.find_by_id.return_value = ChatJobLookupResult(
            id="job-1", title="Backend Dev", posted_by_id="recruiter-1", company_id="c"
        )
        return CreateSystemMessageHandler(conversations, messages, jobs, events)

    def run(self, handler, sender_id: str = "recruiter-1"):  # type: ignore[no-untyped-def]
        return handler.execute(
            CreateSystemMessageCommand("conv-1", sender_id, self.CONTENT, self.KEY)
        )

    async def test_unknown_conversation(self, handler, conversations, messages) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_id.return_value = None
        with pytest.raises(ConversationNotFoundException):
            await self.run(handler)
        messages.create_and_touch_conversation.assert_not_called()

    async def test_refuses_a_non_member_sender(self, handler, messages) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(NotConversationMemberException):
            await self.run(handler, "stranger")
        messages.create_and_touch_conversation.assert_not_called()

    async def test_stores_a_system_message_with_the_idempotency_key(
        self, handler, messages
    ) -> None:  # type: ignore[no-untyped-def]
        await self.run(handler)
        saved: Message = messages.create_and_touch_conversation.await_args.args[0]
        assert saved.conversation_id == "conv-1"
        assert saved.sender_id == "recruiter-1"
        assert saved.message_type == MessageType.SYSTEM
        assert saved.client_message_id == self.KEY
        assert saved.content == self.CONTENT

    async def test_broadcasts_to_the_other_participant(self, handler, events) -> None:  # type: ignore[no-untyped-def]
        dto = await self.run(handler)

        assert dto.message_type == MessageType.SYSTEM
        events.emit.assert_called_once()
        name, event = events.emit.call_args.args
        assert name == MESSAGE_SENT_EVENT
        assert (event.conversation_id, event.sender_id, event.recipient_id, event.job_title) == (
            "conv-1",
            "recruiter-1",
            "candidate-1",
            "Backend Dev",
        )

    async def test_a_redelivered_event_neither_posts_nor_broadcasts_again(
        self, handler, messages, events
    ) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_client_message_id.return_value = make_message(
            sender_id="recruiter-1", message_type=MessageType.SYSTEM, client_message_id=self.KEY
        )

        dto = await self.run(handler)

        assert dto.id == "msg-1"
        messages.create_and_touch_conversation.assert_not_called()
        events.emit.assert_not_called()

    async def test_posts_even_into_a_read_only_conversation(self, handler) -> None:  # type: ignore[no-untyped-def]
        # No application lookup is involved: nothing can refuse a REJECTED/WITHDRAWN one.
        assert (await self.run(handler)).message_type == MessageType.SYSTEM


# ─── DeleteMessage ───────────────────────────────────────────


class TestDeleteMessage:
    @pytest.fixture
    def handler(self, messages, conversations, events):  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(
            sender_id="recruiter-1", content="secret", client_message_id="client-1"
        )
        return DeleteMessageHandler(messages, conversations, events)

    @staticmethod
    def command(user_id: str = "recruiter-1") -> DeleteMessageCommand:
        return DeleteMessageCommand(user_id, "msg-1")

    async def test_unknown_message(self, handler, messages) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = None
        with pytest.raises(MessageNotFoundException):
            await handler.execute(self.command())

    async def test_refuses_someone_other_than_the_sender(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(NotMessageSenderException):
            await handler.execute(self.command("candidate-1"))
        messages.update.assert_not_called()
        events.emit.assert_not_called()

    async def test_does_not_emit_again_for_an_already_deleted_message(
        self, handler, messages, events
    ) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(
            sender_id="recruiter-1", deleted_at=datetime.now(UTC)
        )
        with pytest.raises(MessageAlreadyDeletedException):
            await handler.execute(self.command())
        events.emit.assert_not_called()

    async def test_refuses_to_delete_a_system_message(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(
            sender_id="recruiter-1", message_type=MessageType.SYSTEM
        )
        with pytest.raises(SystemMessageNotDeletableException):
            await handler.execute(self.command())
        messages.update.assert_not_called()
        events.emit.assert_not_called()

    async def test_soft_deletes_and_emits_a_masked_event(self, handler, events) -> None:  # type: ignore[no-untyped-def]
        dto = await handler.execute(self.command())

        assert dto.is_deleted is True
        events.emit.assert_called_once()
        name, event = events.emit.call_args.args
        assert name == MESSAGE_DELETED_EVENT
        assert (event.conversation_id, event.sender_id, event.recipient_id) == (
            "conv-1",
            "recruiter-1",
            "candidate-1",
        )
        # The original content must never leave the server in the broadcast.
        assert event.message.content != "secret"
        assert event.message.attachments == []


# ─── EditMessage ─────────────────────────────────────────────


class TestEditMessage:
    @pytest.fixture
    def handler(self, messages, conversations, events, storage, applications):  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(content="original")
        return EditMessageHandler(
            messages, conversations, events, MessageAttachmentUrlResolver(storage), applications
        )

    @staticmethod
    def command(user_id: str = "candidate-1", content: str = "x") -> EditMessageCommand:
        return EditMessageCommand(user_id, "msg-1", content)

    @pytest.mark.parametrize("status", ["REJECTED", "WITHDRAWN"])
    async def test_refuses_once_the_application_ended(
        self, handler, applications, messages, events, status: str
    ) -> None:  # type: ignore[no-untyped-def]
        applications.find_by_id.return_value = make_application(status)
        with pytest.raises(ConversationClosedException):
            await handler.execute(self.command())
        messages.update.assert_not_called()
        events.emit.assert_not_called()

    async def test_unknown_message(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = None
        with pytest.raises(MessageNotFoundException):
            await handler.execute(self.command())
        events.emit.assert_not_called()

    async def test_refuses_someone_other_than_the_sender(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(NotMessageSenderException):
            await handler.execute(self.command("recruiter-1"))
        messages.update.assert_not_called()
        events.emit.assert_not_called()

    async def test_parent_conversation_gone(self, handler, conversations) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_id.return_value = None
        with pytest.raises(ConversationNotFoundException):
            await handler.execute(self.command())

    async def test_no_emit_when_the_edit_is_refused(self, handler, messages, events) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(deleted_at=datetime.now(UTC))
        with pytest.raises(CannotEditDeletedMessageException):
            await handler.execute(self.command())
        events.emit.assert_not_called()

    async def test_persists_and_emits_message_updated(self, handler, events) -> None:  # type: ignore[no-untyped-def]
        dto = await handler.execute(self.command(content="  edited  "))

        assert dto.content == "edited"
        events.emit.assert_called_once()
        name, event = events.emit.call_args.args
        assert name == MESSAGE_UPDATED_EVENT
        assert (event.conversation_id, event.sender_id, event.recipient_id) == (
            "conv-1",
            "candidate-1",
            "recruiter-1",
        )
        assert event.message.content == "edited"

    async def test_signs_attachment_keys_before_returning_and_broadcasting(
        self, handler, messages, events
    ) -> None:  # type: ignore[no-untyped-def]
        messages.find_by_id.return_value = make_message(
            attachments=[
                MessageAttachment(
                    file_name="cv.pdf",
                    file_url=ATTACHMENT_KEY,
                    mime_type="application/pdf",
                    file_size=10,
                    message_id="msg-1",
                )
            ]
        )

        dto = await handler.execute(self.command(content="edited"))

        assert dto.attachments[0].file_url == SIGNED_URL
        assert events.emit.call_args.args[1].message.attachments[0].file_url == SIGNED_URL


# ─── MarkConversationRead ────────────────────────────────────


class TestMarkConversationRead:
    async def test_unknown_conversation(self, conversations) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_id.return_value = None
        with pytest.raises(EntityNotFoundException):
            await MarkConversationReadHandler(conversations).execute(
                MarkConversationReadCommand("candidate-1", "conv-1")
            )

    async def test_refuses_a_non_member(self, conversations) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(UnauthorizedDomainException):
            await MarkConversationReadHandler(conversations).execute(
                MarkConversationReadCommand("stranger", "conv-1")
            )

    async def test_marks_the_member_read(self, conversations) -> None:  # type: ignore[no-untyped-def]
        await MarkConversationReadHandler(conversations).execute(
            MarkConversationReadCommand("candidate-1", "conv-1")
        )
        conversation_id, user_id, at = conversations.mark_member_read.await_args.args
        assert (conversation_id, user_id) == ("conv-1", "candidate-1")
        assert isinstance(at, datetime)


# ─── GetUnreadMessageCount ───────────────────────────────────


async def test_unread_count_is_the_repository_total_for_the_user(messages) -> None:  # type: ignore[no-untyped-def]
    messages.count_unread_for_user.return_value = 7
    result = await GetUnreadMessageCountHandler(messages).execute(
        GetUnreadMessageCountQuery("user-1")
    )
    assert result.count == 7
    messages.count_unread_for_user.assert_awaited_once_with("user-1")


async def test_unread_count_is_zero_when_nothing_is_unread(messages) -> None:  # type: ignore[no-untyped-def]
    messages.count_unread_for_user.return_value = 0
    result = await GetUnreadMessageCountHandler(messages).execute(
        GetUnreadMessageCountQuery("user-1")
    )
    assert result.count == 0


# ─── ListMyConversations ─────────────────────────────────────


def make_row(index: int) -> ConversationListRow:
    conversation = make_conversation(
        id=f"conv-{index}",
        job_id=f"job-{index}",
        application_id=f"app-{index}",
        candidate_id="user-1",
        recruiter_id=f"recruiter-{index}",
    )
    return ConversationListRow(
        conversation=conversation,
        membership=ConversationMember(
            id=f"member-{index}",
            conversation_id=conversation.id,
            user_id="user-1",
            role=ChatParticipantRole.CANDIDATE,
        ),
        # Only the first conversation's recruiter has ever read it.
        other_membership=ConversationMember(
            id=f"other-member-{index}",
            conversation_id=conversation.id,
            user_id=conversation.recruiter_id,
            role=ChatParticipantRole.RECRUITER,
            last_read_at=datetime(2026, 1, 1, 10, tzinfo=UTC) if index == 1 else None,
        ),
    )


class TestListMyConversations:
    @pytest.fixture
    def handler(self, conversations, messages, jobs, applications, users, storage):  # type: ignore[no-untyped-def]
        return ListMyConversationsHandler(
            conversations,
            messages,
            jobs,
            applications,
            users,
            MessageAttachmentUrlResolver(storage),
        )

    async def test_one_batched_call_per_lookup_regardless_of_page_size(
        self, handler, conversations, messages, jobs, applications, users
    ) -> None:  # type: ignore[no-untyped-def]
        rows = [make_row(1), make_row(2), make_row(3)]
        conversations.find_many_for_user.return_value = PaginatedConversationRows(
            items=rows, total=3
        )
        jobs.find_many_by_ids.return_value = {
            r.conversation.job_id: ChatJobLookupResult(
                id=r.conversation.job_id,
                title=f"Title for {r.conversation.job_id}",
                posted_by_id="x",
                company_id="y",
            )
            for r in rows
        }
        applications.find_many_by_ids.return_value = {
            r.conversation.application_id: make_application(
                "PENDING", id=r.conversation.application_id, user_id="user-1"
            )
            for r in rows
        }
        users.find_many_by_ids.return_value = {
            r.conversation.recruiter_id: ChatUserLookupResult(
                id=r.conversation.recruiter_id,
                full_name=f"Recruiter {r.conversation.recruiter_id}",
                avatar_url=None,
                role="RECRUITER",
            )
            for r in rows
        }

        result = await handler.execute(ListMyConversationsQuery("user-1", 1, 10))

        for batched in (
            jobs.find_many_by_ids,
            applications.find_many_by_ids,
            users.find_many_by_ids,
            messages.find_last_messages,
            messages.count_unread_for_conversations,
        ):
            batched.assert_awaited_once()
        jobs.find_by_id.assert_not_called()
        applications.find_by_id.assert_not_called()
        users.find_by_id.assert_not_called()

        assert len(result.conversations) == 3
        first = result.conversations[0]
        assert first.id == "conv-1"
        assert first.job_title == "Title for job-1"
        assert first.application_status == "PENDING"
        assert (first.other_participant.id, first.other_participant.full_name) == (
            "recruiter-1",
            "Recruiter recruiter-1",
        )
        assert first.unread_count == 0
        assert first.last_message is None
        assert first.other_last_read_at == datetime(2026, 1, 1, 10, tzinfo=UTC)
        # A participant who never read the conversation has no "seen" time.
        assert result.conversations[1].other_last_read_at is None

    async def test_falls_back_when_a_lookup_misses(
        self, handler, conversations, jobs, applications, users
    ) -> None:  # type: ignore[no-untyped-def]
        conversations.find_many_for_user.return_value = PaginatedConversationRows(
            items=[make_row(1)], total=1
        )
        jobs.find_many_by_ids.return_value = {}
        applications.find_many_by_ids.return_value = {}
        users.find_many_by_ids.return_value = {
            "recruiter-1": ChatUserLookupResult(
                id="recruiter-1", full_name="Recruiter One", avatar_url=None, role="RECRUITER"
            )
        }

        result = await handler.execute(ListMyConversationsQuery("user-1", 1, 10))

        dto = result.conversations[0]
        assert (dto.job_title, dto.application_status, dto.unread_count) == ("", "", 0)
