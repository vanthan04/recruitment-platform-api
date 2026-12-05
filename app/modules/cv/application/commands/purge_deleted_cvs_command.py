from __future__ import annotations

import logging
from datetime import timedelta

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.time import utcnow
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort
from app.modules.cv.domain.repositories.cv_repository import ICvRepository

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30


class PurgeDeletedCvsCommand(Command[None]):
    """Dispatched by the daily cron. DeleteCvHandler only soft-deletes and never
    touches the stored file, so without this every "deleted" CV's file would
    stay in the bucket forever. Purges the DB row and the object once a CV has
    been soft-deleted for longer than the retention window."""


@command_handler(PurgeDeletedCvsCommand)
class PurgeDeletedCvsHandler(ICommandHandler[PurgeDeletedCvsCommand, None]):
    def __init__(self, cv_repository: ICvRepository, cv_storage: ICvStoragePort) -> None:
        self._cvs = cv_repository
        self._storage = cv_storage

    async def execute(self, command: PurgeDeletedCvsCommand) -> None:
        cutoff = utcnow() - timedelta(days=RETENTION_DAYS)
        candidates = await self._cvs.find_soft_deleted_before(cutoff)

        purged = failures = 0
        for cv in candidates:
            try:
                # Best-effort: an object that is already gone (or a transient
                # storage error) must not stop the DB row from being purged. A
                # stray object with no row is harmless clutter; a row that is
                # never purged because storage flaked once is a permanent leak.
                try:
                    await self._storage.delete(cv.file_key)
                except Exception as error:
                    logger.warning(
                        "Failed to delete stored object for purged CV %s (key: %s): %s",
                        cv.id,
                        cv.file_key,
                        error,
                    )
                await self._cvs.delete(cv.id)
                purged += 1
            except Exception:
                failures += 1
                logger.exception("Failed to purge soft-deleted CV %s", cv.id)

        if purged or failures:
            failed = f", {failures} failed" if failures else ""
            logger.info(
                "Purged %d soft-deleted CV(s) past the %d-day retention window%s",
                purged,
                RETENTION_DAYS,
                failed,
            )
