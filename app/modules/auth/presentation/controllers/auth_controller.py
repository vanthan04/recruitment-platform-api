from __future__ import annotations

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

from app.common.config.settings import Settings
from app.common.controller import Controller
from app.common.dtos.api_response import ApiJSONResponse, ApiResponse
from app.common.exceptions.http_exception import UnauthorizedException
from app.common.guards.guards import CurrentUser, Inject
from app.common.strategies.oauth_strategies import (
    FacebookStrategy,
    GoogleStrategy,
    OAuthStrategy,
)
from app.common.strategies.social_profile import SocialProfileError
from app.common.utils.oauth_state import (
    OAUTH_STATE_COOKIE,
    build_oauth_state,
    generate_oauth_nonce,
    is_valid_oauth_nonce,
    oauth_state_cookie_options,
    parse_oauth_state,
)
from app.modules.auth.application.auth_service import AuthService
from app.modules.auth.application.commands.register_command import RegisterInput
from app.modules.auth.application.queries.login_query import LoginInput
from app.modules.auth.presentation.dtos.auth_dtos import (
    ChangePasswordDto,
    ForgotPasswordDto,
    LoginRequestDto,
    RefreshTokenDto,
    RegisterRequestDto,
    ResetPasswordDto,
    SocialExchangeDto,
    VerifyEmailDto,
)

# Realtime socket handshakes (chat, video room, monitoring) authenticate by
# reading this cookie: a browser cannot attach an Authorization header to a WS
# handshake. REST calls keep using the JSON-body access_token as a Bearer
# header; this cookie is additive. It is NOT the frontend BFF's own session
# cookie, which lives on the frontend's domain.
ACCESS_TOKEN_COOKIE = "access_token"
ACCESS_TOKEN_COOKIE_MAX_AGE_SECONDS = 15 * 60  # matches the 15m access token expiry

# Real deployments should leave AUTH_THROTTLE_LIMIT at its default (5): it is
# the brute-force defense. The e2e run raises it.
AUTH_THROTTLE = lambda settings: settings.auth_throttle_limit  # noqa: E731

auth_controller = Controller("/auth", tags=["auth"])
controller = auth_controller


def _with_access_cookie(body, access_token: str, settings: Settings) -> ApiJSONResponse:
    response = ApiJSONResponse(body, status_code=200)
    is_production = settings.is_production
    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        access_token,
        max_age=ACCESS_TOKEN_COOKIE_MAX_AGE_SECONDS,
        path="/",
        httponly=True,
        secure=is_production,
        # Cross-origin frontend in production needs SameSite=None (only honored
        # with Secure). Locally both run on localhost, so Lax works over HTTP.
        samesite="none" if is_production else "lax",
    )
    return response


def _clear_access_cookie(response: Response) -> Response:
    response.delete_cookie(ACCESS_TOKEN_COOKIE, path="/")
    return response


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=302)  # Express res.redirect() default


@controller.post("/register", public=True, throttle=AUTH_THROTTLE, summary="Register a new user")
async def register(dto: RegisterRequestDto, auth: AuthService = Inject(AuthService)):
    result = await auth.register(
        RegisterInput(
            email=dto.email, password=dto.password, full_name=dto.full_name, role=dto.role
        )
    )
    return ApiResponse.ok(
        result, "User created successfully. Please check your email to verify your account."
    )


@controller.post(
    "/login", public=True, throttle=AUTH_THROTTLE, status_code=200, summary="Login user"
)
async def login(
    dto: LoginRequestDto,
    auth: AuthService = Inject(AuthService),
    settings: Settings = Inject(Settings),
):
    result = await auth.login(LoginInput(email=dto.email, password=dto.password))
    return _with_access_cookie(
        ApiResponse.ok(result, "Logged in successfully"), result["access_token"], settings
    )


@controller.post(
    "/verify",
    public=True,
    throttle=AUTH_THROTTLE,
    status_code=200,
    summary="Verify email using code",
)
async def verify(dto: VerifyEmailDto, auth: AuthService = Inject(AuthService)):
    result = await auth.verify_email(dto.code)
    return ApiResponse.ok(None, result["message"])


@controller.post(
    "/forgot-password",
    public=True,
    throttle=AUTH_THROTTLE,
    status_code=200,
    summary="Request password reset",
)
async def forgot_password(dto: ForgotPasswordDto, auth: AuthService = Inject(AuthService)):
    result = await auth.forgot_password(dto.email)
    return ApiResponse.ok(None, result["message"])


@controller.post(
    "/reset-password",
    public=True,
    throttle=AUTH_THROTTLE,
    status_code=200,
    summary="Reset password using code",
)
async def reset_password(dto: ResetPasswordDto, auth: AuthService = Inject(AuthService)):
    result = await auth.reset_password(dto.code, dto.new_password)
    return ApiResponse.ok(None, result["message"])


@controller.post("/change-password", status_code=200, summary="Change password (Authenticated)")
async def change_password(
    me: CurrentUser, dto: ChangePasswordDto, auth: AuthService = Inject(AuthService)
):
    result = await auth.change_password(me.id, dto.old_password, dto.new_password)
    return ApiResponse.ok(None, result["message"])


@controller.post(
    "/logout",
    status_code=200,
    summary="Logout current device (revokes the given refresh token)",
)
async def logout(me: CurrentUser, dto: RefreshTokenDto, auth: AuthService = Inject(AuthService)):
    await auth.logout(me.id, dto.refresh_token)
    return _clear_access_cookie(
        ApiJSONResponse(ApiResponse.ok(None, "Logged out successfully"), status_code=200)
    )


@controller.post(
    "/logout-all",
    status_code=200,
    summary="Logout from all devices (revokes every active session)",
)
async def logout_all(me: CurrentUser, auth: AuthService = Inject(AuthService)):
    await auth.logout_all(me.id)
    return _clear_access_cookie(
        ApiJSONResponse(
            ApiResponse.ok(None, "Logged out from all devices successfully"), status_code=200
        )
    )


@controller.post("/refresh", public=True, status_code=200, summary="Refresh JWT tokens")
async def refresh(
    dto: RefreshTokenDto,
    auth: AuthService = Inject(AuthService),
    settings: Settings = Inject(Settings),
):
    result = await auth.refresh_tokens(dto.refresh_token)
    return _with_access_cookie(
        ApiResponse.ok(result, "Token refreshed successfully"), result["access_token"], settings
    )


# ── Social login ─────────────────────────────────────────────────────────


def _start_oauth(request: Request, strategy: OAuthStrategy, settings: Settings) -> Response:
    """The initiation request mints a CSRF nonce, stores it in a short-lived
    cookie and carries it (plus the requested ?role=) through the provider's
    redirect inside the opaque ``state``."""
    role = request.query_params.get("role")
    nonce = generate_oauth_nonce()
    response = _redirect(strategy.authorization_url(build_oauth_state(nonce, role or None)))
    response.set_cookie(
        OAUTH_STATE_COOKIE, nonce, **oauth_state_cookie_options(settings.is_production)
    )
    return response


async def _oauth_route(
    request: Request,
    strategy: OAuthStrategy,
    not_configured_error: str,
    settings: Settings,
    auth: AuthService,
) -> Response:
    """One handler for both the initiation and the callback route, like the
    Passport guard sitting on both in NestJS."""
    frontend_url = settings.frontend_url
    if not strategy.is_configured:
        return _redirect(f"{frontend_url}/auth/callback?error={not_configured_error}")

    query = request.query_params
    # Only a request without `code`/`error` is an initiation: minting a nonce on
    # the callback would overwrite the cookie the callback has to verify against.
    if "code" not in query and "error" not in query:
        return _start_oauth(request, strategy, settings)
    if "error" in query:
        raise UnauthorizedException()  # the user denied consent at the provider

    return await _handle_social_callback(request, strategy, settings, auth)


async def _handle_social_callback(
    request: Request, strategy: OAuthStrategy, settings: Settings, auth: AuthService
) -> Response:
    frontend_url = settings.frontend_url

    def finish(query: str) -> Response:
        response = _redirect(f"{frontend_url}/auth/callback?{query}")
        # Single-use: consumed regardless of outcome, so a captured callback URL
        # can't be replayed against a second cookie-bearing browser.
        options = oauth_state_cookie_options(settings.is_production)
        response.delete_cookie(
            OAUTH_STATE_COOKIE,
            path=options["path"],
            secure=options["secure"],
            httponly=options["httponly"],
            samesite=options["samesite"],
        )
        return response

    # Verified before anything else: this is what stops login CSRF (an
    # attacker's callback URL replayed into a victim's browser) since the nonce
    # only exists in the cookie of the browser that started the flow.
    parsed_state = parse_oauth_state(request.query_params.get("state"))
    cookie_nonce = request.cookies.get(OAUTH_STATE_COOKIE)
    if parsed_state is None or not is_valid_oauth_nonce(cookie_nonce, parsed_state.nonce):
        return finish("error=OAUTH_STATE_MISMATCH")

    # Never let a callback route answer a full-page browser redirect with raw
    # JSON: every failure lands the user back on the frontend.
    try:
        profile = await strategy.fetch_profile(request.query_params["code"])
        if isinstance(profile, SocialProfileError):
            return finish(f"error={profile.error}")
        result = await auth.social_login(profile, parsed_state.role)
    except Exception:
        return finish("error=OAUTH_FAILED")
    return finish(f"code={result['code']}")


@controller.get("/google", public=True, summary="Start Google login (redirects to Google)")
async def google_auth(
    request: Request,
    strategy: GoogleStrategy = Inject(GoogleStrategy),
    settings: Settings = Inject(Settings),
    auth: AuthService = Inject(AuthService),
):
    return await _oauth_route(request, strategy, "GOOGLE_NOT_CONFIGURED", settings, auth)


@controller.get(
    "/google/callback", public=True, summary="Google OAuth callback (redirects to frontend)"
)
async def google_callback(
    request: Request,
    strategy: GoogleStrategy = Inject(GoogleStrategy),
    settings: Settings = Inject(Settings),
    auth: AuthService = Inject(AuthService),
):
    return await _oauth_route(request, strategy, "GOOGLE_NOT_CONFIGURED", settings, auth)


@controller.get("/facebook", public=True, summary="Start Facebook login (redirects to Facebook)")
async def facebook_auth(
    request: Request,
    strategy: FacebookStrategy = Inject(FacebookStrategy),
    settings: Settings = Inject(Settings),
    auth: AuthService = Inject(AuthService),
):
    return await _oauth_route(request, strategy, "FACEBOOK_NOT_CONFIGURED", settings, auth)


@controller.get(
    "/facebook/callback", public=True, summary="Facebook OAuth callback (redirects to frontend)"
)
async def facebook_callback(
    request: Request,
    strategy: FacebookStrategy = Inject(FacebookStrategy),
    settings: Settings = Inject(Settings),
    auth: AuthService = Inject(AuthService),
):
    return await _oauth_route(request, strategy, "FACEBOOK_NOT_CONFIGURED", settings, auth)


@controller.post(
    "/social/exchange",
    public=True,
    throttle=AUTH_THROTTLE,
    status_code=200,
    summary="Exchange a social-login code for JWT tokens",
)
async def social_exchange(
    dto: SocialExchangeDto,
    auth: AuthService = Inject(AuthService),
    settings: Settings = Inject(Settings),
):
    result = await auth.exchange_social_code(dto.code)
    return _with_access_cookie(
        ApiResponse.ok(result, "Logged in successfully"), result["access_token"], settings
    )
