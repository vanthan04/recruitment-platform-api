from __future__ import annotations

from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.exceptions.cv_exceptions import CvDownloadAccessDeniedException
from app.modules.cv.domain.repositories.cv_repository import ICvRepository


async def ensure_can_read(cvs: ICvRepository, cv: Cv, requester_id: str) -> None:
    """The owning candidate, or a recruiter whose job an application with this
    CV was submitted to: never a general "browse any candidate's CV" read."""
    if cv.user_id == requester_id:
        return
    if not await cvs.has_recruiter_access(cv.id, requester_id):
        raise CvDownloadAccessDeniedException()
