"""Port of the NestJS auth specs: login handler, register handler, social login."""

from __future__ import annotations

from unittest.mock import ANY, AsyncMock, create_autospec

import pytest

from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.security.passwords import compare_password, hash_password
from app.common.strategies.social_profile import SocialProfile
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.commands.register_command import (
    RegisterCommand,
    RegisterHandler,
    RegisterInput,
)
from app.modules.auth.application.commands.social_login_command import (
    SocialLoginCommand,
    SocialLoginHandler,
)
from app.modules.auth.application.ports.auth_mail_service_port import IAuthMailServicePort
from app.modules.auth.application.ports.auth_user_repository_port import (
    UNSET,
    AuthUserRecord,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.login_attempt_tracker_port import (
    ILoginAttemptTrackerPort,
)
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)
from app.modules.auth.application.queries.login_query import LoginHandler, LoginInput, LoginQuery
from app.modules.auth.domain.exceptions.auth_exceptions import (
    AccountBlockedException,
    AccountLockedException,
    EmailAlreadyRegisteredException,
    EmailNotVerifiedException,
    InvalidCredentialsException,
)


@pytest.fixture
def users() -> AsyncMock:
    return create_autospec(IAuthUserRepositoryPort, instance=True)


def user(**overrides: object) -> AuthUserRecord:
    fields: dict[str, object] = {
        "id": "user-1",
        "email": "a@b.com",
        "role": UserRole.CANDIDATE,
        "status": UserStatus.ACTIVE,
        "password": None,
    }
    fields.update(overrides)
    return AuthUserRecord(**fields)  # type: ignore[arg-type]


class TestLoginHandler:
    @pytest.fixture
    def attempts(self) -> AsyncMock:
        tracker = create_autospec(ILoginAttemptTrackerPort, instance=True)
        tracker.is_locked.return_value = False
        return tracker

    @pytest.fixture
    def handler(self, users, attempts) -> LoginHandler:
        return LoginHandler(users, attempts)

    @staticmethod
    def query(password: str = "correct-password") -> LoginQuery:
        return LoginQuery(LoginInput(email="a@b.com", password=password))

    async def test_unknown_user(self, handler, users, attempts) -> None:
        users.find_by_email.return_value = None
        with pytest.raises(InvalidCredentialsException):
            await handler.execute(self.query())
        attempts.register_failure.assert_awaited_once_with("a@b.com")

    async def test_wrong_password(self, handler, users, attempts) -> None:
        users.find_by_email.return_value = user(password=await hash_password("correct-password"))
        with pytest.raises(InvalidCredentialsException):
            await handler.execute(self.query("wrong-password"))
        attempts.register_failure.assert_awaited_once_with("a@b.com")
        attempts.reset_on_success.assert_not_called()

    async def test_social_only_account_has_no_password(self, handler, users) -> None:
        users.find_by_email.return_value = user(password=None)
        with pytest.raises(InvalidCredentialsException):
            await handler.execute(self.query())

    async def test_returns_the_user_on_correct_credentials(self, handler, users, attempts) -> None:
        record = user(password=await hash_password("correct-password"))
        users.find_by_email.return_value = record
        assert await handler.execute(self.query()) is record
        attempts.reset_on_success.assert_awaited_once_with("a@b.com")

    async def test_blocked_user(self, handler, users) -> None:
        users.find_by_email.return_value = user(
            password=await hash_password("correct-password"), status=UserStatus.BLOCKED
        )
        with pytest.raises(AccountBlockedException):
            await handler.execute(self.query())

    async def test_pending_user(self, handler, users) -> None:
        users.find_by_email.return_value = user(
            password=await hash_password("correct-password"), status=UserStatus.PENDING
        )
        with pytest.raises(EmailNotVerifiedException):
            await handler.execute(self.query())

    async def test_locked_account_skips_the_password_check(self, handler, users, attempts) -> None:
        attempts.is_locked.return_value = True
        with pytest.raises(AccountLockedException):
            await handler.execute(self.query())
        users.find_by_email.assert_not_called()


class TestRegisterHandler:
    @pytest.fixture
    def mail(self) -> AsyncMock:
        return create_autospec(IAuthMailServicePort, instance=True)

    @pytest.fixture
    def tokens(self) -> AsyncMock:
        return create_autospec(IVerificationTokenRepositoryPort, instance=True)

    @pytest.fixture
    def handler(self, users, mail, tokens) -> RegisterHandler:
        return RegisterHandler(users, mail, tokens)

    @staticmethod
    def command() -> RegisterCommand:
        return RegisterCommand(
            RegisterInput(
                email="new@b.com",
                password="Password123!",
                full_name="New User",
                role=UserRole.CANDIDATE,
            )
        )

    async def test_rejects_a_registered_email(self, handler, users) -> None:
        users.exists_by_email.return_value = True
        with pytest.raises(EmailAlreadyRegisteredException):
            await handler.execute(self.command())
        users.save.assert_not_called()

    async def test_creates_a_pending_user_and_sends_the_code(
        self, handler, users, mail, tokens
    ) -> None:
        users.exists_by_email.return_value = False
        users.save.return_value = user(id="user-9", email="new@b.com", status=UserStatus.PENDING)

        result = await handler.execute(self.command())

        assert result == {"email": "new@b.com"}
        saved = users.save.await_args.args[0]
        assert saved.status == UserStatus.PENDING
        assert saved.password != "Password123!"
        assert await compare_password("Password123!", saved.password)
        tokens.create.assert_awaited_once_with("user-9", ANY, ANY, ANY)

        # The mailed code is what the stored hash was made from.
        sent = mail.send_email.await_args.args[0]
        code = sent.text.rsplit(" ", 1)[-1]
        assert tokens.create.await_args.args[2] == hash_token(code)

    async def test_still_succeeds_when_the_email_fails(self, handler, users, mail) -> None:
        users.exists_by_email.return_value = False
        users.save.return_value = user(email="new@b.com", status=UserStatus.PENDING)
        mail.send_email.side_effect = RuntimeError("SMTP down")
        assert await handler.execute(self.command()) == {"email": "new@b.com"}


class TestSocialLoginHandler:
    @pytest.fixture
    def codes(self) -> AsyncMock:
        return create_autospec(IOauthLoginCodeRepositoryPort, instance=True)

    @pytest.fixture
    def handler(self, users, codes) -> SocialLoginHandler:
        return SocialLoginHandler(users, codes)

    @staticmethod
    def profile(provider: str = "GOOGLE") -> SocialProfile:
        return SocialProfile(
            provider=provider,  # type: ignore[arg-type]
            provider_id="provider-1",
            email="a@b.com",
            full_name="Social User",
        )

    async def test_existing_provider_user_gets_a_code(self, handler, users, codes) -> None:
        users.find_by_google_id.return_value = user()
        result = await handler.execute(SocialLoginCommand(self.profile()))
        users.save.assert_not_called()
        codes.create.assert_awaited_once_with("user-1", hash_token(result["code"]), ANY)

    async def test_links_the_provider_to_an_account_found_by_email(self, handler, users) -> None:
        users.find_by_google_id.return_value = None
        users.find_by_email.return_value = user()
        users.save.return_value = user()
        await handler.execute(SocialLoginCommand(self.profile()))
        saved = users.save.await_args.args[0]
        assert (saved.id, saved.google_id) == ("user-1", "provider-1")
        assert saved.role is UNSET
        assert saved.password is UNSET

    async def test_creates_a_new_active_candidate(self, handler, users) -> None:
        users.find_by_google_id.return_value = None
        users.find_by_email.return_value = None
        users.save.return_value = user()
        await handler.execute(SocialLoginCommand(self.profile()))
        saved = users.save.await_args.args[0]
        assert saved.role == UserRole.CANDIDATE
        assert saved.status == UserStatus.ACTIVE
        assert saved.full_name == "Social User"

    async def test_honors_a_recruiter_role(self, handler, users) -> None:
        users.find_by_google_id.return_value = None
        users.find_by_email.return_value = None
        users.save.return_value = user()
        await handler.execute(SocialLoginCommand(self.profile(), "RECRUITER"))
        assert users.save.await_args.args[0].role == UserRole.RECRUITER

    async def test_drops_a_spoofed_admin_role(self, handler, users) -> None:
        users.find_by_google_id.return_value = None
        users.find_by_email.return_value = None
        users.save.return_value = user()
        await handler.execute(SocialLoginCommand(self.profile(), "ADMIN"))
        assert users.save.await_args.args[0].role == UserRole.CANDIDATE

    async def test_facebook_looks_up_by_facebook_id(self, handler, users) -> None:
        users.find_by_facebook_id.return_value = user()
        await handler.execute(SocialLoginCommand(self.profile("FACEBOOK")))
        users.find_by_facebook_id.assert_awaited_once_with("provider-1")
        users.find_by_google_id.assert_not_called()
