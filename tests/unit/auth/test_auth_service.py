"""Port of auth.service.spec.ts: social-code exchange, refresh rotation, logout."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.events.event_bus import EventBus
from app.common.security.jwt_service import JwtService
from app.common.utils.token_hash import hash_token
from app.modules.auth.application.auth_service import AuthService
from app.modules.auth.application.ports.auth_user_repository_port import (
    AuthUserRecord,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
    StoredOauthLoginCode,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
    StoredRefreshToken,
)
from app.modules.auth.domain.exceptions.auth_exceptions import (
    AccountBlockedException,
    InvalidOrExpiredExchangeCodeException,
    InvalidRefreshTokenException,
    RefreshTokenAccessDeniedException,
)
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
)
from tests.factories import make_settings

SETTINGS = make_settings()
ACTIVE = AuthUserRecord(
    id="user-1", email="a@b.com", role=UserRole.CANDIDATE, status=UserStatus.ACTIVE
)


@pytest.fixture
def users() -> AsyncMock:
    return create_autospec(IAuthUserRepositoryPort, instance=True)


@pytest.fixture
def refresh_tokens() -> AsyncMock:
    return create_autospec(IRefreshTokenRepositoryPort, instance=True)


@pytest.fixture
def codes() -> AsyncMock:
    return create_autospec(IOauthLoginCodeRepositoryPort, instance=True)


@pytest.fixture
def events() -> MagicMock:
    return create_autospec(EventBus, instance=True)


@pytest.fixture
def service(users, refresh_tokens, codes, events) -> AuthService:
    return AuthService(
        users,
        refresh_tokens,
        codes,
        JwtService(),
        SETTINGS,
        CommandBus(),
        QueryBus(),
        events,
    )


def stored_code(user_id: str = "user-1") -> StoredOauthLoginCode:
    return StoredOauthLoginCode(
        id="code-1",
        user_id=user_id,
        code_hash="hash",
        expires_at=datetime(2999, 1, 1),
        used_at=None,
    )


def stored_refresh(token: str, user_id: str = "user-1") -> StoredRefreshToken:
    return StoredRefreshToken(
        id="rt-1",
        user_id=user_id,
        token_hash=hash_token(token),
        expires_at=datetime(2999, 1, 1),
        revoked_at=None,
    )


class TestExchangeSocialCode:
    async def test_unknown_or_used_code(self, service, codes) -> None:
        codes.find_valid_by_hash.return_value = None
        with pytest.raises(InvalidOrExpiredExchangeCodeException):
            await service.exchange_social_code("bad-code")

    async def test_marks_used_and_mints_a_token_pair(
        self, service, codes, users, refresh_tokens
    ) -> None:
        codes.find_valid_by_hash.return_value = stored_code()
        users.find_by_id.return_value = ACTIVE

        tokens = await service.exchange_social_code("good-code")

        codes.find_valid_by_hash.assert_awaited_once_with(hash_token("good-code"))
        codes.mark_used.assert_awaited_once_with("code-1")
        assert set(tokens) == {"access_token", "refresh_token"}
        refresh_tokens.create.assert_awaited_once()

    async def test_blocked_user(self, service, codes, users, refresh_tokens) -> None:
        codes.find_valid_by_hash.return_value = stored_code()
        users.find_by_id.return_value = AuthUserRecord(
            id="user-1", email="a@b.com", role=UserRole.CANDIDATE, status=UserStatus.BLOCKED
        )
        with pytest.raises(AccountBlockedException):
            await service.exchange_social_code("good-code")
        refresh_tokens.create.assert_not_called()

    async def test_user_no_longer_exists(self, service, codes, users) -> None:
        codes.find_valid_by_hash.return_value = stored_code()
        users.find_by_id.return_value = None
        with pytest.raises(InvalidOrExpiredExchangeCodeException):
            await service.exchange_social_code("good-code")


class TestTokens:
    def test_claims_match_the_nest_api(self, service) -> None:
        jwt = JwtService()
        tokens = service.get_tokens("user-1", "a@b.com", UserRole.RECRUITER)
        access = jwt.verify(tokens["access_token"], secret=SETTINGS.jwt_secret)
        refresh = jwt.verify(tokens["refresh_token"], secret=SETTINGS.jwt_refresh_secret)
        assert (access.sub, access.email, access.role) == ("user-1", "a@b.com", "RECRUITER")
        assert refresh.sub == "user-1"
        # 15m access token, 7d refresh token.
        assert access.exp is not None and refresh.exp is not None
        assert timedelta(seconds=refresh.exp - access.exp) > timedelta(days=6)

    def test_two_refresh_tokens_in_the_same_second_differ(self, service) -> None:
        first = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)
        second = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)
        assert first["refresh_token"] != second["refresh_token"]


class TestRefreshTokens:
    async def test_rejects_a_token_with_a_bad_signature(self, service) -> None:
        with pytest.raises(InvalidRefreshTokenException):
            await service.refresh_tokens("not-a-jwt")

    async def test_access_token_is_not_a_refresh_token(self, service) -> None:
        access = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)["access_token"]
        with pytest.raises(InvalidRefreshTokenException):
            await service.refresh_tokens(access)

    async def test_revoked_or_unknown_token(self, service, refresh_tokens) -> None:
        token = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)["refresh_token"]
        refresh_tokens.find_valid_by_hash.return_value = None
        with pytest.raises(RefreshTokenAccessDeniedException):
            await service.refresh_tokens(token)

    async def test_rotates_for_an_active_user(self, service, refresh_tokens, users) -> None:
        token = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)["refresh_token"]
        refresh_tokens.find_valid_by_hash.return_value = stored_refresh(token)
        users.find_by_id.return_value = ACTIVE

        new_tokens = await service.refresh_tokens(token)

        refresh_tokens.revoke_by_hash.assert_awaited_once_with("user-1", hash_token(token))
        assert new_tokens["refresh_token"] != token
        stored_hash = refresh_tokens.create.await_args.args[1]
        assert stored_hash == hash_token(new_tokens["refresh_token"])

    async def test_blocked_user_is_not_rotated(self, service, refresh_tokens, users) -> None:
        token = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)["refresh_token"]
        refresh_tokens.find_valid_by_hash.return_value = stored_refresh(token)
        users.find_by_id.return_value = AuthUserRecord(
            id="user-1", email="a@b.com", role=UserRole.CANDIDATE, status=UserStatus.BLOCKED
        )
        with pytest.raises(AccountBlockedException):
            await service.refresh_tokens(token)
        refresh_tokens.revoke_by_hash.assert_not_called()

    async def test_user_no_longer_exists(self, service, refresh_tokens, users) -> None:
        token = service.get_tokens("user-1", "a@b.com", UserRole.CANDIDATE)["refresh_token"]
        refresh_tokens.find_valid_by_hash.return_value = stored_refresh(token)
        users.find_by_id.return_value = None
        with pytest.raises(RefreshTokenAccessDeniedException):
            await service.refresh_tokens(token)


class TestLogout:
    async def test_logout_revokes_one_session(self, service, refresh_tokens, events) -> None:
        await service.logout("user-1", "refresh-token")
        refresh_tokens.revoke_by_hash.assert_awaited_once_with(
            "user-1", hash_token("refresh-token")
        )
        assert events.emit.call_args.args[0] == USER_SESSION_REVOKED_EVENT
        assert events.emit.call_args.args[1].user_id == "user-1"

    async def test_logout_all_revokes_every_session(self, service, refresh_tokens, events) -> None:
        await service.logout_all("user-1")
        refresh_tokens.revoke_all_for_user.assert_awaited_once_with("user-1")
        assert events.emit.call_args.args[0] == USER_SESSION_REVOKED_EVENT
