from __future__ import annotations

import logging
from collections.abc import Callable

from app.modules.interview.application.ports.mail_port import (
    IInterviewMailPort,
    InterviewMailOptions,
)
from app.modules.interview.application.ports.user_lookup_port import IInterviewUserLookupPort
from app.modules.interview.application.utils.interview_mail import InterviewEmail


async def email_candidate(
    users: IInterviewUserLookupPort,
    mail: IInterviewMailPort,
    logger: logging.Logger,
    *,
    candidate_id: str,
    interview_id: str,
    build: Callable[[], InterviewEmail],
) -> None:
    """Emails the candidate about a change that is already committed. A mail
    failure is a notification problem, not a reason to report the request as
    failed (which would also invite a retry), so it is logged, never raised.
    The log names the user and interview by id, not by email address."""
    candidate = await users.find_by_id(candidate_id)
    if candidate is None:
        return
    try:
        email = build()
        await mail.send_email(
            InterviewMailOptions(to=candidate.email, subject=email.subject, html=email.html)
        )
    except Exception:
        logger.exception(
            "Failed to email candidate %s about interview %s", candidate.id, interview_id
        )
