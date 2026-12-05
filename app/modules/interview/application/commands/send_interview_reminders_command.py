from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.time import utcnow
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
)
from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
from app.modules.interview.application.ports.mail_port import (
    IInterviewMailPort,
    InterviewMailOptions,
)
from app.modules.interview.application.ports.user_lookup_port import (
    IInterviewUserLookupPort,
    InterviewUserLookupResult,
)
from app.modules.interview.application.utils.ensure_application_interviewable import (
    is_application_interviewable,
)
from app.modules.interview.application.utils.interview_mail import (
    InterviewReminderParams,
    build_interview_reminder_email,
)
from app.modules.interview.domain.entities.interview_schedule import (
    INTERVIEW_REMINDER_LEAD,
    InterviewSchedule,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)

logger = logging.getLogger("SendInterviewRemindersHandler")

BATCH_SIZE = 200
"""Upper bound per run. Runs are frequent, so anything beyond is picked up on the next one."""


@dataclass(frozen=True)
class SendInterviewRemindersResult:
    considered: int
    """Interviews in the next 24h that had no reminder yet."""
    reminded: int
    """Interviews a reminder was actually sent for."""


class SendInterviewRemindersCommand(Command[SendInterviewRemindersResult]):
    """Internal command — dispatched by SendInterviewRemindersCron, not exposed via a controller."""

    def __init__(self, now: datetime | None = None) -> None:
        self.now = now or utcnow()


@command_handler(SendInterviewRemindersCommand)
class SendInterviewRemindersHandler(
    ICommandHandler[SendInterviewRemindersCommand, SendInterviewRemindersResult]
):
    def __init__(
        self,
        interview_repository: IInterviewScheduleRepository,
        application_lookup: IInterviewApplicationLookupPort,
        job_lookup: IInterviewJobLookupPort,
        user_lookup: IInterviewUserLookupPort,
        mail_port: IInterviewMailPort,
    ) -> None:
        self._interviews = interview_repository
        self._applications = application_lookup
        self._jobs = job_lookup
        self._users = user_lookup
        self._mail = mail_port

    async def execute(self, command: SendInterviewRemindersCommand) -> SendInterviewRemindersResult:
        now = command.now
        interviews = await self._interviews.find_unreminded_starting_between(
            now, now + INTERVIEW_REMINDER_LEAD, BATCH_SIZE
        )

        reminded = 0
        for interview in interviews:
            # One bad interview (a lookup that throws, say) must not stop the
            # reminders for everyone after it in the batch.
            try:
                if await self._remind(interview, now):
                    reminded += 1
            except Exception:
                logger.exception("Failed to process interview reminder for %s", interview.id)

        if reminded > 0:
            logger.info(
                "Sent interview reminders for %s of %s upcoming interview(s)",
                reminded,
                len(interviews),
            )
        return SendInterviewRemindersResult(considered=len(interviews), reminded=reminded)

    async def _remind(self, interview: InterviewSchedule, now: datetime) -> bool:
        # The 24h scan is a superset — this is where timing is decided.
        if not interview.is_reminder_due(now):
            return False

        application = await self._applications.find_by_id(interview.job_application_id)
        # An interview whose application has since ended (rejected, withdrawn,
        # hired) is moot — reminding someone about it would be wrong. It is left
        # unclaimed; the status can't go back, so it just stays skipped.
        if application is None or not is_application_interviewable(application.status):
            return False

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            return False

        candidate, recruiter = await asyncio.gather(
            self._users.find_by_id(application.user_id),
            self._users.find_by_id(job.posted_by_id),
        )
        if candidate is None and recruiter is None:
            return False

        # Claim *before* sending: the claim is atomic, so when two instances
        # overlap (a deploy) only one gets to send. The price is at-most-once —
        # a mail failure below is logged, not retried, which matches how the
        # booking emails treat mail failures.
        if not await self._interviews.claim_reminder(interview.id, interview.scheduled_at, now):
            return False

        recipients: list[tuple[InterviewUserLookupResult, Literal["candidate", "recruiter"]]] = []
        if candidate is not None:
            recipients.append((candidate, "candidate"))
        if recruiter is not None:
            recipients.append((recruiter, "recruiter"))

        # Independent sends: the recruiter's failing must not cost the candidate
        # their reminder (or the other way round).
        for user, audience in recipients:
            try:
                email = build_interview_reminder_email(
                    InterviewReminderParams(
                        job_title=job.title,
                        scheduled_at=interview.scheduled_at,
                        location=interview.location,
                        meeting_link=interview.meeting_link,
                        use_room=interview.use_room,
                        note=interview.note,
                        now=now,
                        audience=audience,
                        candidate_name=candidate.full_name if candidate else None,
                    )
                )
                await self._mail.send_email(
                    InterviewMailOptions(to=user.email, subject=email.subject, html=email.html)
                )
            except Exception:
                logger.exception(
                    "Failed to send interview reminder to %s %s for interview %s",
                    audience,
                    user.id,
                    interview.id,
                )

        return True
