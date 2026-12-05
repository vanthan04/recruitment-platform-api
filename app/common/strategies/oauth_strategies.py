"""Google / Facebook OAuth 2.0 authorization-code flow (replaces passport-google-oauth20 /
passport-facebook).

Same provider endpoints, scopes and profile fields the Passport strategies
used, so existing app registrations (client ids, callback URLs) keep working.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from urllib.parse import urlencode

import httpx

from app.common.config.settings import Settings
from app.common.strategies.social_profile import SocialProfile, SocialProfileError

HTTP_TIMEOUT_SECONDS = 10.0


class OAuthProviderError(Exception):
    """Token exchange or profile fetch failed at the provider."""


class OAuthStrategy(ABC):
    name: str

    @property
    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def authorization_url(self, state: str) -> str: ...

    @abstractmethod
    async def fetch_profile(self, code: str) -> SocialProfile | SocialProfileError: ...

    async def _post_form(self, url: str, data: dict[str, str]) -> dict:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.post(url, data=data, headers={"Accept": "application/json"})
        if response.status_code >= 400:
            raise OAuthProviderError(f"{self.name} token exchange failed ({response.status_code})")
        return response.json()

    async def _get_json(self, url: str, params: dict[str, str], token: str | None = None) -> dict:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.get(url, params=params, headers=headers)
        if response.status_code >= 400:
            raise OAuthProviderError(f"{self.name} profile request failed ({response.status_code})")
        return response.json()


class GoogleStrategy(OAuthStrategy):
    name = "google"
    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"

    def __init__(self, settings: Settings) -> None:
        self._client_id = settings.google_client_id
        self._client_secret = settings.google_client_secret
        self._callback_url = (
            settings.google_callback_url or "http://localhost:8080/api/v1/auth/google/callback"
        )

    @property
    def is_configured(self) -> bool:
        return bool(self._client_id)

    def authorization_url(self, state: str) -> str:
        query = {
            "response_type": "code",
            "client_id": self._client_id or "",
            "redirect_uri": self._callback_url,
            "scope": "email profile",
            "state": state,
        }
        return f"{self.AUTH_URL}?{urlencode(query)}"

    async def fetch_profile(self, code: str) -> SocialProfile | SocialProfileError:
        token = await self._post_form(
            self.TOKEN_URL,
            {
                "grant_type": "authorization_code",
                "code": code,
                "client_id": self._client_id or "",
                "client_secret": self._client_secret or "",
                "redirect_uri": self._callback_url,
            },
        )
        access_token = token.get("access_token")
        if not access_token:
            raise OAuthProviderError("google returned no access token")
        info = await self._get_json(self.USERINFO_URL, {}, token=access_token)
        email = info.get("email")
        if not email:
            return SocialProfileError("EMAIL_REQUIRED")
        return SocialProfile(
            provider="GOOGLE",
            provider_id=str(info.get("sub")),
            email=email,
            full_name=info.get("name"),
            avatar_url=info.get("picture"),
        )


class FacebookStrategy(OAuthStrategy):
    name = "facebook"
    GRAPH_VERSION = "v3.2"  # passport-facebook 3.x default
    # passport-facebook's profileFields ['id', 'emails', 'name', 'picture.type(large)'].
    PROFILE_FIELDS = "id,email,last_name,first_name,middle_name,picture.type(large)"

    def __init__(self, settings: Settings) -> None:
        self._client_id = settings.facebook_client_id
        self._client_secret = settings.facebook_client_secret
        self._callback_url = (
            settings.facebook_callback_url or "http://localhost:8080/api/v1/auth/facebook/callback"
        )

    @property
    def is_configured(self) -> bool:
        return bool(self._client_id)

    def authorization_url(self, state: str) -> str:
        query = {
            "response_type": "code",
            "client_id": self._client_id or "",
            "redirect_uri": self._callback_url,
            "state": state,
        }
        return f"https://www.facebook.com/{self.GRAPH_VERSION}/dialog/oauth?{urlencode(query)}"

    async def fetch_profile(self, code: str) -> SocialProfile | SocialProfileError:
        token = await self._post_form(
            f"https://graph.facebook.com/{self.GRAPH_VERSION}/oauth/access_token",
            {
                "code": code,
                "client_id": self._client_id or "",
                "client_secret": self._client_secret or "",
                "redirect_uri": self._callback_url,
            },
        )
        access_token = token.get("access_token")
        if not access_token:
            raise OAuthProviderError("facebook returned no access token")
        info = await self._get_json(
            f"https://graph.facebook.com/{self.GRAPH_VERSION}/me",
            {"fields": self.PROFILE_FIELDS, "access_token": access_token},
        )
        email = info.get("email")
        if not email:
            return SocialProfileError("EMAIL_REQUIRED")
        name_parts = [info.get("first_name"), info.get("middle_name"), info.get("last_name")]
        full_name = " ".join(p for p in name_parts if p) or None
        picture = ((info.get("picture") or {}).get("data") or {}).get("url")
        return SocialProfile(
            provider="FACEBOOK",
            provider_id=str(info.get("id")),
            email=email,
            full_name=full_name,
            avatar_url=picture,
        )
