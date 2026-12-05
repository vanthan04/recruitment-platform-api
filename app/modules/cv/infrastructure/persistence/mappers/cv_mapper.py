from __future__ import annotations

from app.common.database.models import CvModel
from app.modules.cv.domain.entities.cv import Cv
from app.modules.cv.domain.value_objects.cv_file_type import CvFileType
from app.modules.cv.domain.value_objects.cv_status import CvStatus


class CvMapper:
    @staticmethod
    def to_domain(raw: CvModel) -> Cv:
        return Cv(
            id=raw.id,
            title=raw.title,
            original_name=raw.original_name,
            file_type=CvFileType(raw.file_type),
            mime_type=raw.mime_type,
            file_size=raw.file_size,
            file_key=raw.file_key,
            status=CvStatus(raw.status),
            deleted_at=raw.deleted_at,
            user_id=raw.user_id,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )
