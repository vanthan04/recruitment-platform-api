"""Adapters from the interview module's ports to the other modules' repositories
and the mail service."""

from __future__ import annotations

from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
    InterviewApplicationLookupResult,
)
from app.modules.interview.application.ports.job_lookup_port import (
    IInterviewJobLookupPort,
    InterviewJobLookupResult,
)
from app.modules.interview.application.ports.mail_port import (
    IInterviewMailPort,
    InterviewMailOptions,
)
from app.modules.interview.application.ports.user_lookup_port import (
    IInterviewUserLookupPort,
    InterviewUserLookupResult,
)
from app.modules.job.domain.repositories.job_repository import IJobRepository
from app.modules.mail.domain.ports.mail_service_port import EmailOptions, IMailService
from app.modules.user.domain.repositories.user_repository import IUserRepository


class InterviewApplicationLookupAdapter(IInterviewApplicationLookupPort):
    def __init__(self, application_repository: IJobApplicationRepository) -> None:
        self._applications = application_repository

    async def find_by_id(self, application_id: str) -> InterviewApplicationLookupResult | None:
        application = await self._applications.find_by_id(application_id)
        if application is None:
            return None
        return InterviewApplicationLookupResult(
            id=application.id,
            user_id=application.user_id,
            job_id=application.job_id,
            status=application.status.value,
        )


class InterviewJobLookupAdapter(IInterviewJobLookupPort):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def find_by_id(self, job_id: str) -> InterviewJobLookupResult | None:
        job = await self._jobs.find_by_id(job_id)
        if job is None:
            return None
        return InterviewJobLookupResult(id=job.id, title=job.title, posted_by_id=job.posted_by_id)


class InterviewUserLookupAdapter(IInterviewUserLookupPort):
    def __init__(self, user_repository: IUserRepository) -> None:
        self._users = user_repository

    async def find_by_id(self, user_id: str) -> InterviewUserLookupResult | None:
        user = await self._users.find_by_id_with_profile(user_id)
        if user is None:
            return None
        profile = user.profile
        return InterviewUserLookupResult(
            id=user.id,
            email=user.email,
            # `profile?.fullName ?? email`: only a missing name falls back.
            full_name=(
                profile.full_name if profile and profile.full_name is not None else user.email
            ),
        )


class InterviewMailAdapter(IInterviewMailPort):
    def __init__(self, mail_service: IMailService) -> None:
        self._mail = mail_service

    async def send_email(self, options: InterviewMailOptions) -> None:
        await self._mail.send_email(
            EmailOptions(
                to=options.to, subject=options.subject, html=options.html, text=options.text
            )
        )
