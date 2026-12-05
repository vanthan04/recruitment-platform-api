"""Port of the NestJS notification-module specs (entity, commands, query, listener),
plus the shared application-status label constant."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.common.constants.application_status_label import (
    APPLICATION_STATUS_LABEL_VI,
    application_status_label_vi,
)
from app.common.cqrs.bus import CommandBus
from app.common.events.event_bus import EventBus
from app.modules.application.domain.value_objects.application_status import ApplicationStatus
from app.modules.application.infrastructure.events.application_status_changed_event import (
    APPLICATION_STATUS_CHANGED_EVENT,
    ApplicationStatusChangedEvent,
)
from app.modules.application.infrastructure.events.job_applied_event import (
    JOB_APPLIED_EVENT,
    JobAppliedEvent,
)
from app.modules.notification.application.commands.create_notification_command import (
    CreateNotificationCommand,
    CreateNotificationHandler,
)
from app.modules.notification.application.commands.mark_all_as_read_command import (
    MarkAllAsReadCommand,
    MarkAllAsReadHandler,
)
from app.modules.notification.application.commands.mark_as_read_command import (
    MarkAsReadCommand,
    MarkAsReadHandler,
)
from app.modules.notification.application.queries.list_my_notifications_query import (
    ListMyNotificationsHandler,
    ListMyNotificationsQuery,
)
from app.modules.notification.domain.entities.notification import Notification
from app.modules.notification.domain.exceptions.notification_exceptions import (
    NotificationAlreadyReadException,
    NotificationNotFoundException,
)
from app.modules.notification.domain.ports.notification_service_port import NotifyInput
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
    PaginatedNotifications,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType
from app.modules.notification.infrastructure.listeners.application_events_listener import (
    ApplicationEventsListener,
)
from app.modules.notification.infrastructure.persistence.mappers.notification_mapper import (
    NotificationMapper,
)
from app.modules.notification.infrastructure.services.notification_service import (
    NotificationService,
)


def make_notification(**overrides: Any) -> Notification:
    fields: dict[str, Any] = {
        "id": "n-1",
        "user_id": "user-1",
        "type": NotificationType.NEW_APPLICATION,
        "title": "T",
        "message": "M",
        "created_at": datetime(2026, 1, 1),
    }
    fields.update(overrides)
    return Notification(**fields)


@pytest.fixture
def repo() -> AsyncMock:
    mock = create_autospec(INotificationRepository, instance=True)

    async def echo(n: Notification) -> Notification:
        return n

    mock.save.side_effect = echo
    mock.update.side_effect = echo
    return mock


@pytest.fixture
def command_bus() -> AsyncMock:
    return create_autospec(CommandBus, instance=True)


# ─── Entity ──────────────────────────────────────────────


def test_entity_defaults_to_unread_without_metadata() -> None:
    n = Notification(user_id="u", type=NotificationType.NEW_MESSAGE, title="t", message="m")
    assert n.read_at is None
    assert n.metadata is None
    assert n.is_read is False


def test_entity_marks_an_unread_notification_as_read() -> None:
    n = make_notification()
    n.mark_as_read()
    assert n.read_at is not None
    assert n.is_read is True


def test_entity_refuses_to_mark_twice() -> None:
    n = make_notification(read_at=datetime(2026, 1, 2))
    with pytest.raises(NotificationAlreadyReadException) as info:
        n.mark_as_read()
    assert info.value.code == "NOTIFICATION_ALREADY_READ"
    assert info.value.message == "Notification is already read"


# ─── CreateNotificationHandler ───────────────────────────


async def test_create_saves_an_unread_notification(repo: AsyncMock) -> None:
    await CreateNotificationHandler(repo).execute(
        CreateNotificationCommand(
            "user-1", NotificationType.NEW_APPLICATION, "Title", "Message", {"jobId": "job-1"}
        )
    )
    saved = repo.save.await_args.args[0]
    assert (saved.user_id, saved.type, saved.title, saved.message) == (
        "user-1",
        NotificationType.NEW_APPLICATION,
        "Title",
        "Message",
    )
    assert saved.metadata == {"jobId": "job-1"}
    assert saved.read_at is None


async def test_create_defaults_metadata_to_none(repo: AsyncMock) -> None:
    await CreateNotificationHandler(repo).execute(
        CreateNotificationCommand("user-1", NotificationType.NEW_MESSAGE, "T", "M")
    )
    assert repo.save.await_args.args[0].metadata is None


# ─── MarkAllAsReadHandler ────────────────────────────────


async def test_mark_all_delegates_to_the_repository(repo: AsyncMock) -> None:
    await MarkAllAsReadHandler(repo).execute(MarkAllAsReadCommand("user-1"))
    repo.mark_all_as_read.assert_awaited_once_with("user-1")


# ─── MarkAsReadHandler ───────────────────────────────────


async def test_mark_as_read_missing_notification(repo: AsyncMock) -> None:
    repo.find_by_id.return_value = None
    with pytest.raises(NotificationNotFoundException) as info:
        await MarkAsReadHandler(repo).execute(MarkAsReadCommand("user-1", "n-1"))
    assert info.value.code == "NOTIFICATION_NOT_FOUND"
    assert info.value.message == 'Notification with id "n-1" not found'


async def test_mark_as_read_someone_elses_notification_is_not_found(repo: AsyncMock) -> None:
    repo.find_by_id.return_value = make_notification(user_id="user-2")
    with pytest.raises(NotificationNotFoundException):
        await MarkAsReadHandler(repo).execute(MarkAsReadCommand("user-1", "n-1"))
    repo.update.assert_not_called()


async def test_mark_as_read_persists_and_returns_the_dto(repo: AsyncMock) -> None:
    repo.find_by_id.return_value = make_notification()
    dto = await MarkAsReadHandler(repo).execute(MarkAsReadCommand("user-1", "n-1"))
    assert repo.update.await_args.args[0].read_at is not None
    assert dto.id == "n-1"
    assert dto.read_at is not None


# ─── ListMyNotificationsHandler ──────────────────────────


async def test_list_paginates_and_echoes_page_and_limit(repo: AsyncMock) -> None:
    repo.find_all_by_user_paginated.return_value = PaginatedNotifications(
        notifications=[make_notification()], total=7
    )
    result = await ListMyNotificationsHandler(repo).execute(
        ListMyNotificationsQuery("user-1", 2, 5)
    )
    repo.find_all_by_user_paginated.assert_awaited_once_with("user-1", 2, 5)
    assert [n.id for n in result.notifications] == ["n-1"]
    assert (result.total, result.page, result.limit) == (7, 2, 5)


# ─── ApplicationEventsListener ───────────────────────────


def job_applied() -> JobAppliedEvent:
    return JobAppliedEvent(
        application_id="app-1",
        user_id="candidate-1",
        job_id="job-1",
        cv_id="cv-1",
        recruiter_id="recruiter-1",
        job_title="Senior Backend Engineer",
    )


def status_changed(status: str = ApplicationStatus.HIRED.value) -> ApplicationStatusChangedEvent:
    return ApplicationStatusChangedEvent(
        application_id="app-1",
        candidate_id="candidate-1",
        job_id="job-1",
        job_title="Senior Backend Engineer",
        status=status,
    )


async def test_listener_notifies_the_recruiter_of_a_new_application(
    command_bus: AsyncMock,
) -> None:
    await ApplicationEventsListener(command_bus).handle_job_applied(job_applied())
    command = command_bus.execute.await_args.args[0]
    assert isinstance(command, CreateNotificationCommand)
    assert command.user_id == "recruiter-1"
    assert command.type == NotificationType.NEW_APPLICATION
    assert command.title == "Có đơn ứng tuyển mới"
    assert command.message == 'Bạn có đơn ứng tuyển mới cho vị trí "Senior Backend Engineer"'
    assert command.metadata == {"applicationId": "app-1", "jobId": "job-1"}


async def test_listener_tells_the_candidate_the_status_label(command_bus: AsyncMock) -> None:
    await ApplicationEventsListener(command_bus).handle_application_status_changed(status_changed())
    command_bus.execute.assert_awaited_once()
    command = command_bus.execute.await_args.args[0]
    assert command.user_id == "candidate-1"
    assert command.type == NotificationType.APPLICATION_STATUS_CHANGED
    assert command.title == "Đơn ứng tuyển được cập nhật"
    assert command.message == (
        'Đơn ứng tuyển của bạn cho vị trí "Senior Backend Engineer" '
        'đã chuyển sang trạng thái "Đã tuyển"'
    )
    assert command.metadata == {"applicationId": "app-1", "jobId": "job-1", "status": "HIRED"}
    # The status code stays in metadata (clients rely on it) but never leaks into the text.
    assert "HIRED" not in command.message


async def test_listener_swallows_a_failed_new_application_notification(
    command_bus: AsyncMock, caplog: pytest.LogCaptureFixture
) -> None:
    command_bus.execute.side_effect = RuntimeError("db down")
    await ApplicationEventsListener(command_bus).handle_job_applied(job_applied())
    assert "Failed to create notification for job.applied (application app-1)" in caplog.text


async def test_listener_swallows_a_failed_status_notification(
    command_bus: AsyncMock, caplog: pytest.LogCaptureFixture
) -> None:
    command_bus.execute.side_effect = RuntimeError("db down")
    await ApplicationEventsListener(command_bus).handle_application_status_changed(status_changed())
    assert "application.status_changed (application app-1)" in caplog.text


async def test_listener_is_wired_to_the_event_bus(command_bus: AsyncMock) -> None:
    bus = EventBus()
    ApplicationEventsListener(command_bus).register(bus)

    bus.emit(JOB_APPLIED_EVENT, job_applied())
    bus.emit(APPLICATION_STATUS_CHANGED_EVENT, status_changed())
    for _ in range(3):
        await asyncio.sleep(0)

    users = [call.args[0].user_id for call in command_bus.execute.await_args_list]
    assert users == ["recruiter-1", "candidate-1"]


# ─── NotificationService ─────────────────────────────────


async def test_service_dispatches_create_notification(command_bus: AsyncMock) -> None:
    await NotificationService(command_bus).notify(
        NotifyInput(
            user_id="user-1",
            type=NotificationType.NEW_MESSAGE,
            title="T",
            message="M",
            metadata={"conversationId": "c-1"},
        )
    )
    command = command_bus.execute.await_args.args[0]
    assert isinstance(command, CreateNotificationCommand)
    assert (command.user_id, command.type, command.metadata) == (
        "user-1",
        NotificationType.NEW_MESSAGE,
        {"conversationId": "c-1"},
    )


# ─── NotificationMapper ──────────────────────────────────


def test_mapper_leaves_metadata_alone_when_there_is_none() -> None:
    data = NotificationMapper.to_persistence(make_notification())
    assert "metadata_" not in data
    with_meta = NotificationMapper.to_persistence(make_notification(metadata={"a": 1}))
    assert with_meta["metadata_"] == {"a": 1}


# ─── Status labels ───────────────────────────────────────


def test_labels_cover_every_status_and_nothing_else() -> None:
    assert set(APPLICATION_STATUS_LABEL_VI) == {s.value for s in ApplicationStatus}


def test_labels_never_use_the_raw_enum_name() -> None:
    for status, label in APPLICATION_STATUS_LABEL_VI.items():
        assert label != status


def test_label_for_a_known_status() -> None:
    assert application_status_label_vi("HIRED") == "Đã tuyển"


def test_label_falls_back_to_the_raw_status() -> None:
    assert application_status_label_vi("SOMETHING_NEW") == "SOMETHING_NEW"
