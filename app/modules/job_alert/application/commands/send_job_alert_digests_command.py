from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.time import utcnow
from app.modules.job_alert.application.ports.job_search_port import (
    IJobAlertJobSearchPort,
    JobSearchFilters,
)
from app.modules.job_alert.application.ports.mail_port import (
    IJobAlertMailPort,
    JobAlertMailOptions,
)
from app.modules.job_alert.application.ports.user_lookup_port import IJobAlertUserLookupPort
from app.modules.job_alert.domain.entities.saved_search import SavedSearch
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
)

logger = logging.getLogger("SendJobAlertDigestsHandler")

BATCH_SIZE = 200
# How many digest sends (job search + user lookup + mail send) run at once
# within a batch: faster than one at a time, without hammering the mail
# provider or the DB with 200 concurrent calls.
SEND_CONCURRENCY = 15


class SendJobAlertDigestsCommand(Command[None]):
    pass


async def run_with_concurrency[T](
    items: list[T], concurrency: int, task: Callable[[T], Awaitable[None]]
) -> None:
    """Runs ``task`` over ``items`` with at most ``concurrency`` in flight at once."""
    queue = iter(items)

    async def worker() -> None:
        for item in queue:
            await task(item)

    await asyncio.gather(*(worker() for _ in range(min(concurrency, len(items)))))


@command_handler(SendJobAlertDigestsCommand)
class SendJobAlertDigestsHandler(ICommandHandler[SendJobAlertDigestsCommand, None]):
    def __init__(
        self,
        saved_search_repository: ISavedSearchRepository,
        job_search: IJobAlertJobSearchPort,
        user_lookup: IJobAlertUserLookupPort,
        mail: IJobAlertMailPort,
    ) -> None:
        self._saved_searches = saved_search_repository
        self._jobs = job_search
        self._users = user_lookup
        self._mail = mail

    async def execute(self, command: SendJobAlertDigestsCommand) -> None:
        since = utcnow() - timedelta(days=1)
        sent = 0
        failures = 0
        cursor: str | None = None

        async def send(search: SavedSearch) -> None:
            nonlocal sent, failures
            try:
                await self._send_digest_for(search, since)
                sent += 1
            except Exception:
                # One bad address / transient SMTP error must not cancel the
                # digest for everyone processed after them.
                failures += 1
                logger.exception("Failed to send job alert digest for saved search %s", search.id)

        # Keyset-paginated batches rather than one unbounded query: at scale a
        # single findAll plus a sequential loop risks a memory spike and a run
        # long enough to overlap tomorrow's.
        while True:
            batch = await self._saved_searches.find_batch(cursor=cursor, take=BATCH_SIZE)
            if not batch:
                break
            await run_with_concurrency(batch, SEND_CONCURRENCY, send)
            cursor = batch[-1].id

        if sent > 0 or failures > 0:
            suffix = f", {failures} failed" if failures > 0 else ""
            logger.info("Sent %s job alert digest email(s)%s", sent, suffix)

    async def _send_digest_for(self, search: SavedSearch, since: datetime) -> None:
        result = await self._jobs.find_recent_matching_jobs(
            JobSearchFilters(
                keyword=search.keyword,
                location=search.location,
                employment_type=search.employment_type,
                work_mode=search.work_mode,
                category_id=search.category_id,
            ),
            since,
        )
        if result.total == 0:
            return

        user = await self._users.find_by_id(search.user_id)
        if user is None:
            return

        more = result.total - len(result.items)
        # Same body as the NestJS digest (job fields are not HTML-escaped there either).
        html_list = "".join(
            f"<li>{job.title} \u2014 {job.company_name or ''} ({job.location})</li>"
            for job in result.items
        ) + (f"<li>...and {more} more</li>" if more > 0 else "")
        text_list = "\n".join(f"{job.title} \u2014 {job.location}" for job in result.items) + (
            f"\n...and {more} more" if more > 0 else ""
        )

        await self._mail.send_email(
            JobAlertMailOptions(
                to=user.email,
                subject=f"{result.total} new job(s) matching your saved search",
                html=f"<p>Here are new jobs matching your saved search:</p><ul>{html_list}</ul>",
                text=text_list,
            )
        )
