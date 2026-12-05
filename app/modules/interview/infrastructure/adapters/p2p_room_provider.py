from __future__ import annotations

from app.common.config.settings import Settings
from app.common.di.container import Container
from app.modules.interview.application.ports.interview_room_provider_port import (
    IInterviewRoomProvider,
    RoomJoinInfo,
    RoomParticipantContext,
)
from app.modules.interview.infrastructure.rtc.ice_servers import (
    IceConfig,
    build_ice_servers,
    parse_url_list,
)


class P2pRoomProvider(IInterviewRoomProvider):
    """Self-hosted WebRTC: media flows browser-to-browser, signaling goes through
    InterviewRoomGateway, and this adapter only hands out ICE servers (public
    STUN, plus TURN with short-lived credentials when TURN_URLS/TURN_SECRET are
    configured — without TURN, participants behind strict NATs may not connect)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def issue_join_info(self, ctx: RoomParticipantContext) -> RoomJoinInfo:
        s = self._settings
        ice_servers = build_ice_servers(
            IceConfig(
                stun_urls=parse_url_list(s.stun_urls),
                turn_urls=parse_url_list(s.turn_urls),
                turn_secret=s.turn_secret or None,
                ttl_seconds=s.turn_credential_ttl_seconds,
            ),
            ctx.user_id,
        )
        return RoomJoinInfo(provider="p2p", ice_servers=ice_servers)


def room_provider_factory(container: Container) -> IInterviewRoomProvider:
    """The video technology behind the room. Add a case (and an adapter) here to
    support a hosted provider; ROOM_PROVIDER is validated in Settings."""
    match container.resolve(Settings).room_provider:
        case "p2p":
            return container.resolve(P2pRoomProvider)
    raise ValueError("Unsupported ROOM_PROVIDER")  # pragma: no cover - Settings admits only p2p
