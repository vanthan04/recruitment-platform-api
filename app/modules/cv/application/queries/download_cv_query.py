from __future__ import annotations

from datetime import timedelta

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.utils.time import utcnow
from app.modules.cv.application.dto.cv_response_dto import DownloadCvResult
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort
from app.modules.cv.application.queries.cv_access import ensure_can_read
from app.modules.cv.domain.exceptions.cv_exceptions import CvNotFoundException
from app.modules.cv.domain.repositories.cv_repository import ICvRepository

DOWNLOAD_URL_EXPIRY_SECONDS = 300


class DownloadCvQuery(Query[DownloadCvResult]):
    def __init__(self, requester_id: str, cv_id: str) -> None:
        self.requester_id = requester_id
        self.cv_id = cv_id


@query_handler(DownloadCvQuery)
class DownloadCvHandler(IQueryHandler[DownloadCvQuery, DownloadCvResult]):
    def __init__(self, cv_repository: ICvRepository, cv_storage: ICvStoragePort) -> None:
        self._cvs = cv_repository
        self._storage = cv_storage

    async def execute(self, query: DownloadCvQuery) -> DownloadCvResult:
        cv = await self._cvs.find_by_id(query.cv_id)
        if cv is None:
            raise CvNotFoundException(query.cv_id)
        await ensure_can_read(self._cvs, cv, query.requester_id)

        url = await self._storage.get_download_url(cv.file_key, cv.original_name)
        return DownloadCvResult(
            url=url, expires_at=utcnow() + timedelta(seconds=DOWNLOAD_URL_EXPIRY_SECONDS)
        )
