"""Which application statuses open, and which close, a conversation.

Plain strings rather than the application module's ``ApplicationStatus`` enum:
chat reads applications through IChatApplicationLookupPort, whose ``status`` is
a string, and modules don't import each other's domain. Keep in step with
``ApplicationStatus``.
"""

from __future__ import annotations

# From shortlisted through hired. APPLIED/SCREENING: the recruiter hasn't
# committed to the candidate yet. REJECTED/WITHDRAWN: the process is over (an
# existing conversation is not closed by this — see CreateMessageHandler).
CHAT_ELIGIBLE_APPLICATION_STATUSES: tuple[str, ...] = ("SHORTLISTED", "INTERVIEW", "OFFER", "HIRED")

# An existing conversation becomes read-only: the process ended without a
# hire. History stays readable and senders can still delete, but nobody can
# send or edit. HIRED is not closed.
CHAT_CLOSED_APPLICATION_STATUSES: tuple[str, ...] = ("REJECTED", "WITHDRAWN")


def is_chat_eligible_application_status(status: str) -> bool:
    return status in CHAT_ELIGIBLE_APPLICATION_STATUSES


def is_chat_closed_application_status(status: str) -> bool:
    return status in CHAT_CLOSED_APPLICATION_STATUSES
