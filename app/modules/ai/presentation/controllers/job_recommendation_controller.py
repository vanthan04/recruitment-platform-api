from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.ai.application.queries.get_job_recommendations_query import (
    GetJobRecommendationsQuery,
)
from app.modules.ai.presentation.dtos.ai_dtos import JobRecommendationsQueryDto

# Its own path, not `/jobs/recommended`: the job module's `GET /jobs/{id}` would
# claim that path whenever its routes are registered first.
job_recommendation_controller = Controller("/job-recommendations", tags=["job-recommendations"])
controller = job_recommendation_controller


@controller.get(
    "",
    # APPLICATION_CREATE ("can apply for jobs" — candidates only) rather than a new
    # permission: a new one is not granted on an already-seeded environment.
    permissions=[Permission.APPLICATION_CREATE],
    summary="Jobs that match the skills in my analyzed CVs, best first (Candidate only)",
)
async def list_recommendations(
    me: CurrentUser,
    query: Annotated[JobRecommendationsQueryDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(GetJobRecommendationsQuery(me.id, query.limit))
    return ApiResponse.ok(result, "Job recommendations retrieved successfully")
