"""Port of the interview infrastructure specs: schedule/session infra
repositories, ice-servers.util, signal.util and sliding-window-limiter, plus
the P2P room provider."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.common.utils.time import utcnow
from app.modules.chat.infrastructure.gateways.ws_validate import WsValidationException
from app.modules.interview.application.ports.interview_room_provider_port import (
    IceServer,
    RoomParticipantContext,
)
from app.modules.interview.domain.entities.interview_schedule import InterviewSchedule
from app.modules.interview.domain.entities.interview_session import InterviewSession
from app.modules.interview.domain.exceptions.interview_exceptions import (
    InterviewSessionAlreadyOpenException,
)
from app.modules.interview.domain.value_objects.interview_status import InterviewStatus
from app.modules.interview.infrastructure.adapters.p2p_room_provider import P2pRoomProvider
from app.modules.interview.infrastructure.events.interview_room_closed_event import (
    INTERVIEW_ROOM_CLOSED_EVENT,
    InterviewRoomClosedEvent,
)
from app.modules.interview.infrastructure.repositories.interview_schedule_infra_repository import (
    InterviewScheduleInfraRepository,
)
from app.modules.interview.infrastructure.repositories.interview_session_infra_repository import (
    InterviewSessionInfraRepository,
)
from app.modules.interview.infrastructure.rtc.ice_servers import (
    IceConfig,
    build_ice_servers,
    parse_url_list,
)
from app.modules.interview.infrastructure.rtc.signal import (
    MAX_CANDIDATE_LENGTH,
    MAX_SDP_LENGTH,
    parse_signal_payload,
)
from app.modules.interview.infrastructure.rtc.sliding_window_limiter import (
    SlidingWindowLimiter,
)
from tests.factories import make_settings
from tests.unit.interview.helpers import in_hours

# ─── InterviewScheduleInfraRepository.update ────────────────


def schedule_row(interview: InterviewSchedule) -> SimpleNamespace:
    return SimpleNamespace(
        id=interview.id,
        scheduled_at=interview.scheduled_at,
        duration_minutes=None,
        location=interview.location,
        meeting_link=None,
        use_room=False,
        note=None,
        status=interview.status.value,
        reminder_sent_at=None,
        created_at=interview.created_at,
        updated_at=interview.updated_at,
        job_application_id=interview.job_application_id,
        created_by_id=None,
    )


class TestInterviewScheduleInfraRepositoryUpdate:
    @staticmethod
    async def persist(status: InterviewStatus) -> MagicMock:
        interview = InterviewSchedule(
            id="interview-1",
            job_application_id="app-1",
            scheduled_at=in_hours(1),
            location="Office",
            status=status,
        )
        sqlalchemy = MagicMock()
        sqlalchemy.update = AsyncMock(return_value=schedule_row(interview))
        events = MagicMock()
        await InterviewScheduleInfraRepository(sqlalchemy, events).update(interview)
        return events

    @pytest.mark.parametrize(
        "status", [InterviewStatus.COMPLETED, InterviewStatus.CANCELLED, InterviewStatus.NO_SHOW]
    )
    async def test_announces_the_room_closing_when_the_interview_finishes(
        self, status: InterviewStatus
    ) -> None:
        events = await self.persist(status)
        events.emit.assert_called_once_with(
            INTERVIEW_ROOM_CLOSED_EVENT, InterviewRoomClosedEvent("interview-1")
        )

    @pytest.mark.parametrize("status", [InterviewStatus.SCHEDULED, InterviewStatus.RESCHEDULED])
    async def test_stays_silent_while_the_interview_is_still_active(
        self, status: InterviewStatus
    ) -> None:
        events = await self.persist(status)
        events.emit.assert_not_called()

    async def test_claim_reminder_reports_whether_a_row_was_claimed(self) -> None:
        sqlalchemy = MagicMock()
        repository = InterviewScheduleInfraRepository(sqlalchemy, MagicMock())
        at = utcnow()

        sqlalchemy.claim_reminder = AsyncMock(return_value=1)
        assert await repository.claim_reminder("interview-1", at, at) is True
        sqlalchemy.claim_reminder = AsyncMock(return_value=0)
        assert await repository.claim_reminder("interview-1", at, at) is False


# ─── InterviewSessionInfraRepository ────────────────────────


def unique_violation(constraint: str) -> IntegrityError:
    return IntegrityError(
        "INSERT INTO interview_sessions ...",
        {},
        SimpleNamespace(sqlstate="23505", constraint_name=constraint),
    )


def session_row(session: InterviewSession) -> SimpleNamespace:
    return SimpleNamespace(
        id=session.id,
        interview_id="interview-1",
        started_at=session.started_at,
        ended_at=session.ended_at,
        started_by_id=None,
        monitoring_consent_at=None,
        monitoring_notice_version=None,
        created_at=session.created_at,
    )


class TestInterviewSessionInfraRepository:
    @pytest.fixture
    def sqlalchemy(self) -> MagicMock:
        mock = MagicMock()
        mock.create = AsyncMock()
        mock.update = AsyncMock()
        return mock

    @pytest.fixture
    def events(self) -> MagicMock:
        return MagicMock()

    @pytest.fixture
    def repository(
        self, sqlalchemy: MagicMock, events: MagicMock
    ) -> InterviewSessionInfraRepository:
        return InterviewSessionInfraRepository(sqlalchemy, events)

    @staticmethod
    def session() -> InterviewSession:
        return InterviewSession(interview_id="interview-1")

    async def test_save_maps_the_open_session_index_violation(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        sqlalchemy.create.side_effect = unique_violation("interview_sessions_open_unique")
        with pytest.raises(InterviewSessionAlreadyOpenException):
            await repository.save(self.session())

    async def test_save_does_not_swallow_any_other_unique_violation(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        other = unique_violation("interview_sessions_pkey")
        sqlalchemy.create.side_effect = other
        with pytest.raises(IntegrityError) as raised:
            await repository.save(self.session())
        assert raised.value is other

    async def test_save_does_not_swallow_non_database_errors(
        self, sqlalchemy: MagicMock, repository: InterviewSessionInfraRepository
    ) -> None:
        boom = RuntimeError("db down")
        sqlalchemy.create.side_effect = boom
        with pytest.raises(RuntimeError) as raised:
            await repository.save(self.session())
        assert raised.value is boom

    async def test_update_announces_the_room_closing_when_a_session_is_ended(
        self,
        sqlalchemy: MagicMock,
        events: MagicMock,
        repository: InterviewSessionInfraRepository,
    ) -> None:
        ended = self.session()
        ended.end()
        sqlalchemy.update.return_value = session_row(ended)

        await repository.update(ended)

        events.emit.assert_called_once_with(
            INTERVIEW_ROOM_CLOSED_EVENT, InterviewRoomClosedEvent("interview-1")
        )

    async def test_update_stays_silent_while_the_session_is_still_open(
        self,
        sqlalchemy: MagicMock,
        events: MagicMock,
        repository: InterviewSessionInfraRepository,
    ) -> None:
        open_session = self.session()
        sqlalchemy.update.return_value = session_row(open_session)

        await repository.update(open_session)

        events.emit.assert_not_called()


# ─── ice-servers ────────────────────────────────────────────


class TestParseUrlList:
    def test_splits_trims_and_drops_blanks(self) -> None:
        assert parse_url_list(" stun:a:3478, ,turn:b:3478 ,") == ["stun:a:3478", "turn:b:3478"]

    @pytest.mark.parametrize("value", [None, "", "   "])
    def test_returns_an_empty_list_for_blank_input(self, value: str | None) -> None:
        assert parse_url_list(value) == []


NOW_MS = int(datetime(2026, 11, 9, 10, 0).timestamp() * 1000)


def hmac_b64(secret: str, message: str) -> str:
    digest = hmac.new(secret.encode(), message.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


class TestBuildIceServers:
    def test_offers_only_stun_when_no_turn_is_configured(self) -> None:
        servers = build_ice_servers(
            IceConfig(stun_urls=["stun:s:3478"], turn_urls=[], ttl_seconds=3600), "user-1", NOW_MS
        )
        assert servers == [IceServer(urls=["stun:s:3478"])]
        assert servers[0].to_dict() == {"urls": ["stun:s:3478"]}

    def test_does_not_offer_turn_without_a_secret(self) -> None:
        servers = build_ice_servers(
            IceConfig(stun_urls=[], turn_urls=["turn:t:3478"], ttl_seconds=3600), "user-1", NOW_MS
        )
        assert servers == []

    def test_issues_time_limited_turn_credentials_per_the_turn_rest_scheme(self) -> None:
        servers = build_ice_servers(
            IceConfig(
                stun_urls=["stun:s:3478"],
                turn_urls=["turn:t:3478?transport=udp", "turns:t:5349"],
                turn_secret="shared-secret",
                ttl_seconds=600,
            ),
            "user-1",
            NOW_MS,
        )

        username = f"{NOW_MS // 1000 + 600}:user-1"
        assert len(servers) == 2
        assert servers[1].to_dict() == {
            "urls": ["turn:t:3478?transport=udp", "turns:t:5349"],
            "username": username,
            "credential": hmac_b64("shared-secret", username),
        }

    def test_never_leaks_the_shared_secret(self) -> None:
        servers = build_ice_servers(
            IceConfig(
                stun_urls=[],
                turn_urls=["turn:t:3478"],
                turn_secret="shared-secret",
                ttl_seconds=600,
            ),
            "user-1",
            NOW_MS,
        )
        assert "shared-secret" not in json.dumps([s.to_dict() for s in servers])

    def test_gives_each_user_and_each_time_a_different_credential(self) -> None:
        cfg = IceConfig(stun_urls=[], turn_urls=["turn:t:3478"], turn_secret="s", ttl_seconds=600)
        a = build_ice_servers(cfg, "user-1", NOW_MS)[0].credential
        b = build_ice_servers(cfg, "user-2", NOW_MS)[0].credential
        later = build_ice_servers(cfg, "user-1", NOW_MS + 5000)[0].credential
        assert a != b
        assert a != later


class TestP2pRoomProvider:
    async def test_issues_stun_from_settings(self) -> None:
        provider = P2pRoomProvider(make_settings(stun_urls="stun:a:1, stun:b:2"))
        info = await provider.issue_join_info(
            RoomParticipantContext(interview_id="i-1", user_id="u-1", role="CANDIDATE")
        )
        assert info.to_dict() == {
            "provider": "p2p",
            "iceServers": [{"urls": ["stun:a:1", "stun:b:2"]}],
        }

    async def test_adds_turn_when_urls_and_secret_are_set(self) -> None:
        provider = P2pRoomProvider(
            make_settings(stun_urls="", turn_urls="turn:t:3478", turn_secret="s")
        )
        info = await provider.issue_join_info(
            RoomParticipantContext(interview_id="i-1", user_id="u-1", role="RECRUITER")
        )
        [turn] = info.ice_servers
        assert turn.urls == ["turn:t:3478"]
        assert turn.username is not None and turn.username.endswith(":u-1")


# ─── signal ─────────────────────────────────────────────────


class TestParseSignalPayload:
    def test_accepts_an_offer_and_copies_only_whitelisted_fields(self) -> None:
        result = parse_signal_payload(
            {"description": {"type": "offer", "sdp": "v=0", "extra": "x"}}
        )
        assert result == {"description": {"type": "offer", "sdp": "v=0"}}

    def test_accepts_a_rollback_without_an_sdp(self) -> None:
        assert parse_signal_payload({"description": {"type": "rollback"}}) == {
            "description": {"type": "rollback"}
        }

    def test_accepts_an_ice_candidate_including_end_of_candidates(self) -> None:
        candidate = {
            "candidate": "candidate:1 1 udp 1 1.2.3.4 5000 typ host",
            "sdpMid": "0",
            "sdpMLineIndex": 0,
            "usernameFragment": "abcd",
        }
        assert parse_signal_payload({"candidate": candidate}) == {"candidate": candidate}
        parse_signal_payload({"candidate": {"candidate": ""}})

    @pytest.mark.parametrize(
        "raw",
        [
            pytest.param(None, id="null"),
            pytest.param([], id="an array"),
            pytest.param("offer", id="a string"),
            pytest.param({}, id="an empty object"),
            pytest.param(
                {"description": {"type": "offer", "sdp": "x"}, "candidate": {"candidate": "c"}},
                id="both description and candidate",
            ),
            pytest.param(
                {"description": {"type": "offer", "sdp": "x"}, "to": "someone"},
                id="an unknown key",
            ),
            pytest.param(
                {"description": {"type": "weird", "sdp": "x"}}, id="an unknown description type"
            ),
            pytest.param({"description": {"type": "offer"}}, id="an offer without sdp"),
            pytest.param({"description": {"type": "offer", "sdp": 5}}, id="a non-string sdp"),
            pytest.param({"candidate": {"candidate": 5}}, id="a non-string candidate"),
            pytest.param(
                {"candidate": {"candidate": "c", "sdpMLineIndex": 1.5}},
                id="a fractional sdpMLineIndex",
            ),
            pytest.param(
                {"candidate": {"candidate": "c", "sdpMLineIndex": 1000}},
                id="a huge sdpMLineIndex",
            ),
            pytest.param({"candidate": {"candidate": "c", "sdpMid": {}}}, id="an object sdpMid"),
        ],
    )
    def test_rejects_invalid_input(self, raw: Any) -> None:
        with pytest.raises(WsValidationException):
            parse_signal_payload(raw)

    def test_rejects_an_oversized_sdp_or_candidate(self) -> None:
        with pytest.raises(WsValidationException):
            parse_signal_payload(
                {"description": {"type": "offer", "sdp": "x" * (MAX_SDP_LENGTH + 1)}}
            )
        with pytest.raises(WsValidationException):
            parse_signal_payload({"candidate": {"candidate": "x" * (MAX_CANDIDATE_LENGTH + 1)}})


# ─── SlidingWindowLimiter ───────────────────────────────────


class TestSlidingWindowLimiter:
    def test_allows_up_to_max_hits_in_the_window_then_refuses(self) -> None:
        limiter = SlidingWindowLimiter(3, 1000)
        assert [limiter.try_consume("a", 0) for _ in range(4)] == [True, True, True, False]

    def test_frees_capacity_as_old_hits_leave_the_window(self) -> None:
        limiter = SlidingWindowLimiter(2, 1000)
        limiter.try_consume("a", 0)
        limiter.try_consume("a", 500)
        assert limiter.try_consume("a", 900) is False
        assert limiter.try_consume("a", 1001) is True

    def test_does_not_count_refused_hits_against_the_window(self) -> None:
        limiter = SlidingWindowLimiter(1, 1000)
        limiter.try_consume("a", 0)
        limiter.try_consume("a", 500)
        assert limiter.try_consume("a", 1001) is True

    def test_tracks_keys_independently_and_clears_one(self) -> None:
        limiter = SlidingWindowLimiter(1, 1000)
        assert limiter.try_consume("a", 0) is True
        assert limiter.try_consume("b", 0) is True
        assert limiter.try_consume("a", 1) is False
        limiter.clear("a")
        assert limiter.try_consume("a", 2) is True
