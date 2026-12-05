from __future__ import annotations

from app.common.config.settings import Settings
from app.common.di.container import Container
from app.common.module import CronJob, Module
from app.common.redis.redis_client import REDIS_CLIENT
from app.common.strategies.oauth_strategies import FacebookStrategy, GoogleStrategy
from app.modules.auth.application.auth_service import AuthService
from app.modules.auth.application.commands.change_password_command import ChangePasswordHandler
from app.modules.auth.application.commands.cleanup_expired_tokens_command import (
    CleanupExpiredTokensHandler,
)
from app.modules.auth.application.commands.forgot_password_command import ForgotPasswordHandler
from app.modules.auth.application.commands.register_command import RegisterHandler
from app.modules.auth.application.commands.reset_password_command import ResetPasswordHandler
from app.modules.auth.application.commands.social_login_command import SocialLoginHandler
from app.modules.auth.application.commands.verify_email_command import VerifyEmailHandler
from app.modules.auth.application.jobs.cleanup_expired_tokens_cron import (
    CLEANUP_EXPIRED_TOKENS_TRIGGER,
    CleanupExpiredTokensCron,
)
from app.modules.auth.application.ports.auth_mail_service_port import IAuthMailServicePort
from app.modules.auth.application.ports.auth_user_repository_port import IAuthUserRepositoryPort
from app.modules.auth.application.ports.login_attempt_tracker_port import (
    ILoginAttemptTrackerPort,
)
from app.modules.auth.application.ports.oauth_login_code_repository_port import (
    IOauthLoginCodeRepositoryPort,
)
from app.modules.auth.application.ports.refresh_token_repository_port import (
    IRefreshTokenRepositoryPort,
)
from app.modules.auth.application.ports.verification_token_repository_port import (
    IVerificationTokenRepositoryPort,
)
from app.modules.auth.application.queries.login_query import LoginHandler
from app.modules.auth.infrastructure.adapters.login_attempt_redis_adapter import (
    LoginAttemptRedisAdapter,
)
from app.modules.auth.infrastructure.adapters.mail_service_adapter import AuthMailAdapter
from app.modules.auth.infrastructure.adapters.user_repository_adapter import AuthUserAdapter
from app.modules.auth.infrastructure.persistence.sqlalchemy.oauth_login_code_sqlalchemy_repository import (  # noqa: E501
    OauthLoginCodeSqlAlchemyRepository,
)
from app.modules.auth.infrastructure.persistence.sqlalchemy.refresh_token_sqlalchemy_repository import (  # noqa: E501
    RefreshTokenSqlAlchemyRepository,
)
from app.modules.auth.infrastructure.persistence.sqlalchemy.verification_token_sqlalchemy_repository import (  # noqa: E501
    VerificationTokenSqlAlchemyRepository,
)
from app.modules.auth.presentation.controllers.auth_controller import auth_controller


def _providers(container: Container) -> None:
    container.bind(AuthService)
    container.bind(GoogleStrategy)
    container.bind(FacebookStrategy)
    container.bind(CleanupExpiredTokensCron)
    container.bind(IAuthUserRepositoryPort, AuthUserAdapter)
    container.bind(IAuthMailServicePort, AuthMailAdapter)
    container.bind(IRefreshTokenRepositoryPort, RefreshTokenSqlAlchemyRepository)
    container.bind(IVerificationTokenRepositoryPort, VerificationTokenSqlAlchemyRepository)
    container.bind(IOauthLoginCodeRepositoryPort, OauthLoginCodeSqlAlchemyRepository)
    container.bind_factory(
        ILoginAttemptTrackerPort,
        lambda c: LoginAttemptRedisAdapter(c.resolve(REDIS_CLIENT), c.resolve(Settings)),
    )


auth_module = Module(
    name="auth",
    providers=_providers,
    command_handlers=[
        RegisterHandler,
        VerifyEmailHandler,
        ForgotPasswordHandler,
        ResetPasswordHandler,
        ChangePasswordHandler,
        CleanupExpiredTokensHandler,
        SocialLoginHandler,
    ],
    query_handlers=[LoginHandler],
    controllers=[auth_controller],
    cron_jobs=[
        CronJob("cleanup-expired-tokens", CleanupExpiredTokensCron, CLEANUP_EXPIRED_TOKENS_TRIGGER)
    ],
)
