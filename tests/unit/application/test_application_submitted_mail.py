"""Confirmation email to the candidate after a successful application."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.common.events.event_bus import EventBus
from app.modules.application.application.ports.mail_port import (
    ApplicationMailOptions,
    IApplicationMailPort,
)
from app.modules.application.application.ports.user_lookup_port import (
    ApplicationCandidateContact,
    IApplicationUserLookupPort,
)
from app.modules.application.application.utils.application_mail import (
    build_application_submitted_email,
)
from app.modules.application.infrastructure.adapters.mail_adapter import ApplicationMailAdapter
from app.modules.application.infrastructure.adapters.user_lookup_adapter import (
    ApplicationUserLookupAdapter,
)
from app.modules.application.infrastructure.events.job_applied_event import (
    JOB_APPLIED_EVENT,
    JobAppliedEvent,
)
from app.modules.application.infrastructure.listeners.application_submitted_mail_listener import (  # noqa: E501
    ApplicationSubmittedMailListener,
)
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService
from app.modules.user.domain.repositories.user_repository import IUserRepository
from tests.factories import make_settings


def make_event(**overrides: Any) -> JobAppliedEvent:
    values: dict[str, Any] = {
        "application_id": "app-1",
        "user_id": "candidate-1",
        "job_id": "job-1",
        "cv_id": "cv-1",
        "recruiter_id": "recruiter-1",
        "job_title": "Backend Engineer",
    }
    values.update(overrides)
    return JobAppliedEvent(**values)


# ─── Email content ───────────────────────────────────────


class TestBuildApplicationSubmittedEmail:
    def test_names_the_job_and_links_to_the_applications_page(self) -> None:
        email = build_application_submitted_email(
            candidate_name="An Nguyen",
            job_title="Backend Engineer",
            applications_url="https://app.example.test/applications",
        )
        assert email.subject == 'Ứng tuyển thành công vị trí "Backend Engineer"'
        assert "Chào An Nguyen," in email.html
        assert "<b>Backend Engineer</b>" in email.html
        assert '<a href="https://app.example.test/applications">' in email.html
        assert '"Backend Engineer"' in email.text
        assert "https://app.example.test/applications" in email.text

    def test_escapes_what_people_typed_in_the_html(self) -> None:
        email = build_application_submitted_email(
            candidate_name="<img src=x>",
            job_title='Dev <script>alert("x")</script>',
            applications_url="https://app.example.test/applications",
        )
        assert "<script>" not in email.html
        assert "<img" not in email.html
        assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in email.html
        assert "&lt;img src=x&gt;" in email.html
        # The subject and the plain-text part are not HTML: kept as typed.
        assert email.subject == 'Ứng tuyển thành công vị trí "Dev <script>alert("x")</script>"'


# ─── Listener ────────────────────────────────────────────


@pytest.fixture
def users() -> AsyncMock:
    port = create_autospec(IApplicationUserLookupPort, instance=True)
    port.find_contact_by_id.return_value = ApplicationCandidateContact(
        id="candidate-1", email="an@example.test", full_name="An Nguyen"
    )
    return port


@pytest.fixture
def mail() -> AsyncMock:
    return create_autospec(IApplicationMailPort, instance=True)


@pytest.fixture
def listener(users: AsyncMock, mail: AsyncMock) -> ApplicationSubmittedMailListener:
    settings = make_settings(frontend_url="https://app.example.test/")
    return ApplicationSubmittedMailListener(users, mail, settings)


class TestApplicationSubmittedMailListener:
    def test_registers_for_job_applied(self, listener: ApplicationSubmittedMailListener) -> None:
        bus = create_autospec(EventBus, instance=True)
        listener.register(bus)
        bus.on.assert_called_once_with(JOB_APPLIED_EVENT, listener.handle_job_applied)

    async def test_emails_the_candidate(
        self, listener: ApplicationSubmittedMailListener, users: AsyncMock, mail: AsyncMock
    ) -> None:
        await listener.handle_job_applied(make_event())

        users.find_contact_by_id.assert_awaited_once_with("candidate-1")
        mail.send_email.assert_awaited_once()
        options: ApplicationMailOptions = mail.send_email.await_args.args[0]
        assert options.to == "an@example.test"
        assert options.subject == 'Ứng tuyển thành công vị trí "Backend Engineer"'
        # Trailing slash of FRONTEND_URL dropped: no "//applications".
        assert options.html is not None
        assert 'href="https://app.example.test/applications"' in options.html
        assert options.text is not None

    async def test_unknown_candidate_sends_nothing(
        self, listener: ApplicationSubmittedMailListener, users: AsyncMock, mail: AsyncMock
    ) -> None:
        users.find_contact_by_id.return_value = None
        await listener.handle_job_applied(make_event())
        mail.send_email.assert_not_awaited()

    async def test_mail_failure_is_logged_by_id_and_swallowed(
        self,
        listener: ApplicationSubmittedMailListener,
        mail: AsyncMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        mail.send_email.side_effect = RuntimeError("smtp down")
        with caplog.at_level(logging.ERROR):
            await listener.handle_job_applied(make_event())

        assert "candidate-1" in caplog.text
        assert "app-1" in caplog.text
        assert "an@example.test" not in caplog.text

    async def test_lookup_failure_is_swallowed(
        self, listener: ApplicationSubmittedMailListener, users: AsyncMock, mail: AsyncMock
    ) -> None:
        users.find_contact_by_id.side_effect = RuntimeError("db down")
        await listener.handle_job_applied(make_event())
        mail.send_email.assert_not_awaited()


# ─── Adapters ────────────────────────────────────────────


class TestFindContactById:
    @pytest.fixture
    def repo(self) -> AsyncMock:
        return create_autospec(IUserRepository, instance=True)

    async def test_returns_email_and_profile_name(self, repo: AsyncMock) -> None:
        repo.find_by_id_with_profile.return_value = SimpleNamespace(
            id="u-1",
            email="an@example.test",
            profile=SimpleNamespace(full_name="An Nguyen", avatar_url=None),
        )
        contact = await ApplicationUserLookupAdapter(repo).find_contact_by_id("u-1")
        assert contact == ApplicationCandidateContact(
            id="u-1", email="an@example.test", full_name="An Nguyen"
        )

    async def test_name_falls_back_to_the_email(self, repo: AsyncMock) -> None:
        repo.find_by_id_with_profile.return_value = SimpleNamespace(
            id="u-1", email="an@example.test", profile=None
        )
        contact = await ApplicationUserLookupAdapter(repo).find_contact_by_id("u-1")
        assert contact is not None
        assert contact.full_name == "an@example.test"

    async def test_unknown_user(self, repo: AsyncMock) -> None:
        repo.find_by_id_with_profile.return_value = None
        assert await ApplicationUserLookupAdapter(repo).find_contact_by_id("u-1") is None


async def test_mail_adapter_forwards_to_the_mail_service() -> None:
    service = create_autospec(IMailService, instance=True)
    await ApplicationMailAdapter(service).send_email(
        ApplicationMailOptions(to="an@example.test", subject="S", html="<p>H</p>", text="T")
    )
    service.send_email.assert_awaited_once_with(
        EmailOptions(to="an@example.test", subject="S", html="<p>H</p>", text="T")
    )
