from __future__ import annotations

from enum import StrEnum


class CvAnalysisStatus(StrEnum):
    """Mirrors the ``CvAnalysisStatus`` enum of the schema."""

    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
