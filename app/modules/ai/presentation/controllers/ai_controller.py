from __future__ import annotations

from app.common.config.settings import Settings
from app.common.controller import Controller
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.ai.application.dto.ai_response_dtos import (
    CandidateMatchResponseDto,
    JobDraftResponseDto,
    MatchingCandidatesResponseDto,
    ScreeningAnswerResponseDto,
)
from app.modules.ai.application.services.ai_matching_service import AiMatchingService
from app.modules.ai.application.services.job_draft_service import JobDraftService
from app.modules.ai.application.services.screening_service import ScreeningService
from app.modules.ai.application.services.skill_suggestion_service import SkillSuggestionService
from app.modules.ai.presentation.dtos.ai_dtos import (
    AskScreeningQuestionDto,
    DraftJobDto,
    SuggestJobSkillsDto,
)

ai_controller = Controller("/jobs", tags=["ai"])
controller = ai_controller


def AI_THROTTLE(settings: Settings) -> int:  # noqa: N802 - reads like the Nest constant
    """Every route here makes a paid LLM call: a cost-abuse guard, tighter than
    the global limit but enough for a recruiter working through several
    candidates/jobs in a minute (AI_THROTTLE_LIMIT, default 10 per minute)."""
    return settings.ai_throttle_limit


@controller.post(
    "/{job_id}/matching-candidates",
    permissions=[Permission.JOB_MATCH_CANDIDATES],
    throttle=AI_THROTTLE,
    summary=(
        "AI-assisted candidate matching for a job (Recruiter owner only) — recommendations "
        "only, never mutates any application/CV/job data"
    ),
)
async def find_matching_candidates(
    job_id: str,
    me: CurrentUser,
    service: AiMatchingService = Inject(AiMatchingService),
):
    result = await service.find_matching_candidates(me.id, job_id)
    return ApiResponse.ok(
        MatchingCandidatesResponseDto(
            job_id=result.job_id,
            matches=[
                CandidateMatchResponseDto(
                    candidate_id=match.candidate_id,
                    score=match.score,
                    matched_skills=match.matched_skills,
                    missing_skills=match.missing_skills,
                    reason=match.reason,
                )
                for match in result.matches
            ],
        ),
        "Matching candidates retrieved successfully",
    )


@controller.post(
    "/{job_id}/candidates/{candidate_id}/screening-questions",
    permissions=[Permission.CANDIDATE_SCREEN],
    throttle=AI_THROTTLE,
    summary=(
        "Ask an AI screening question about one candidate for a job (Recruiter owner only) — "
        "read-only, never mutates any application/CV/job data"
    ),
)
async def ask_screening_question(
    job_id: str,
    candidate_id: str,
    me: CurrentUser,
    dto: AskScreeningQuestionDto,
    service: ScreeningService = Inject(ScreeningService),
):
    answer = await service.ask_question(
        me.id, job_id, candidate_id, dto.question, dto.prior_turns()
    )
    return ApiResponse.ok(
        ScreeningAnswerResponseDto(job_id=job_id, candidate_id=candidate_id, answer=answer),
        "Screening answer generated successfully",
    )


@controller.post(
    "/skill-suggestions",
    permissions=[Permission.JOB_CREATE],
    throttle=AI_THROTTLE,
    summary=(
        "Suggest skills from the platform's existing taxonomy for a job title/description "
        "(Recruiter only) — never invents a skill outside the taxonomy"
    ),
)
async def suggest_job_skills(
    dto: SuggestJobSkillsDto,
    service: SkillSuggestionService = Inject(SkillSuggestionService),
):
    suggested = await service.suggest_skills(dto.title, dto.description)
    return ApiResponse.ok(
        {"suggestedSkills": suggested}, "Skill suggestions generated successfully"
    )


@controller.post(
    "/draft",
    permissions=[Permission.JOB_CREATE],
    throttle=AI_THROTTLE,
    summary=(
        "Draft a job posting from rough notes (Recruiter only) — draft only, never creates a "
        "job; review and submit via POST /jobs to actually post it"
    ),
)
async def draft_job(dto: DraftJobDto, service: JobDraftService = Inject(JobDraftService)):
    draft = await service.draft_job(dto.hints)
    return ApiResponse.ok(
        JobDraftResponseDto(
            title=draft.title,
            description=draft.description,
            requirements=draft.requirements,
            benefits=draft.benefits,
        ),
        "Job draft generated successfully",
    )
