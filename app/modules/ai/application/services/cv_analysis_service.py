from __future__ import annotations

import logging

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from app.modules.ai.domain.entities.cv_analysis import CvAnalysis
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository
from app.modules.ai.infrastructure.text_extraction.cv_text_extractor import CvTextExtractor
from app.modules.ai.prompts.cv_analysis_prompt import CV_ANALYSIS_SYSTEM_PROMPT
from app.modules.ai.schemas.cv_analysis_extraction_schema import (
    EXTRACT_CV_ANALYSIS_TOOL_NAME,
    CvAnalysisExtraction,
    extract_cv_analysis_tool,
)
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort

logger = logging.getLogger("CvAnalysisService")

# A CV is a few pages at most: this bound only keeps one bad upload from
# blowing up the LLM context/cost.
MAX_EXTRACTED_TEXT_CHARS = 20_000


class CvAnalysisService:
    """Analyzes one CV file into a persisted CvAnalysis — once per CV (the
    ``cv.uploaded`` listener, retried by the analyze-pending-cvs cron), never per
    matching request. Never raises: its callers treat one CV's failure as data
    (status FAILED), not an exception to propagate.

    One forced tool call (``tool_choice`` names the one tool), not an agent: the
    model has no path other than returning the extraction schema's shape.
    """

    def __init__(
        self,
        cv_analysis_repository: ICvAnalysisRepository,
        cv_storage: ICvStoragePort,
        text_extractor: CvTextExtractor,
        chat_model: BaseChatModel,
        model_name: str,
    ) -> None:
        self._analyses = cv_analysis_repository
        self._storage = cv_storage
        self._extractor = text_extractor
        self._chat_model = chat_model
        self._model_name = model_name

    async def analyze_cv(self, cv_id: str) -> None:
        existing = await self._analyses.find_by_cv_id(cv_id)
        analysis = existing or CvAnalysis(cv_id=cv_id)

        try:
            file_info = await self._analyses.find_cv_file_info(cv_id)
            if file_info is None:
                logger.warning("CvAnalysisService: Cv %s not found or deleted, skipping", cv_id)
                return

            data = await self._storage.download_buffer(file_info.file_key)
            text = (await self._extractor.extract_text(data, file_info.file_type))[
                :MAX_EXTRACTED_TEXT_CHARS
            ]
            extraction = await self._extract(text)

            analysis.mark_completed(
                summary=extraction.summary,
                skills=extraction.skills,
                experience_years=extraction.experience_years,
                education=extraction.education,
                extracted_text=text,
                model=self._model_name,
            )
            await self._analyses.save(analysis)
            logger.info(
                "CvAnalysisService: analyzed cv %s (%s skills)", cv_id, len(extraction.skills)
            )
        except Exception as error:
            # Never log the CV text — only the failure reason.
            message = str(error) or "Unknown error"
            logger.warning("CvAnalysisService: analysis failed for cv %s: %s", cv_id, message)
            analysis.mark_failed(message)
            try:
                await self._analyses.save(analysis)
            except Exception:
                logger.exception(
                    "CvAnalysisService: failed to persist FAILED status for cv %s", cv_id
                )

    async def _extract(self, text: str) -> CvAnalysisExtraction:
        response = await self._chat_model.bind_tools(
            [extract_cv_analysis_tool], tool_choice=EXTRACT_CV_ANALYSIS_TOOL_NAME
        ).ainvoke([SystemMessage(CV_ANALYSIS_SYSTEM_PROMPT), HumanMessage(f"CV text:\n\n{text}")])

        call = next(
            (
                c
                for c in getattr(response, "tool_calls", None) or []
                if c["name"] == EXTRACT_CV_ANALYSIS_TOOL_NAME
            ),
            None,
        )
        if call is None:
            raise ValueError("AI provider did not call extract_cv_analysis")
        try:
            return CvAnalysisExtraction.model_validate(call["args"])
        except ValidationError as error:
            raise ValueError(f"AI provider returned invalid CV analysis: {error}") from None
