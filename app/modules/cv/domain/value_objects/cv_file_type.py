from __future__ import annotations

from enum import StrEnum


class CvFileType(StrEnum):
    PDF = "PDF"
    DOC = "DOC"
    DOCX = "DOCX"


CV_ALLOWED_MIME_TYPES: dict[str, CvFileType] = {
    "application/pdf": CvFileType.PDF,
    "application/msword": CvFileType.DOC,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": CvFileType.DOCX,
}

CV_FILE_EXTENSIONS: dict[CvFileType, str] = {
    CvFileType.PDF: "pdf",
    CvFileType.DOC: "doc",
    CvFileType.DOCX: "docx",
}
