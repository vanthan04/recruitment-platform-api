from __future__ import annotations

from typing import Annotated

from fastapi import Query, Response

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.job.application.commands.close_job_command import CloseJobCommand
from app.modules.job.application.commands.create_job_command import CreateJobCommand
from app.modules.job.application.commands.delete_job_command import DeleteJobCommand
from app.modules.job.application.commands.reopen_job_command import ReopenJobCommand
from app.modules.job.application.commands.update_job_command import UpdateJobCommand
from app.modules.job.application.queries.get_job_query import GetJobQuery
from app.modules.job.application.queries.list_jobs_query import ListJobsQuery
from app.modules.job.application.queries.list_my_jobs_query import (
    ListMyJobsInput,
    ListMyJobsQuery,
)
from app.modules.job.domain.repositories.job_repository import JobSearchParams
from app.modules.job.presentation.dtos.job_dtos import (
    CreateJobDto,
    ListMyJobsDto,
    SearchJobDto,
    UpdateJobDto,
)

job_controller = Controller("/jobs", tags=["jobs"])
controller = job_controller


def _page_metadata(result) -> dict:  # type: ignore[no-untyped-def]
    return {"total": result.total, "page": result.page, "limit": result.limit}


@controller.post(
    "", permissions=[Permission.JOB_CREATE], summary="Create a new job (Recruiter only)"
)
async def create(me: CurrentUser, dto: CreateJobDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CreateJobCommand(me.id, dto.to_input()))
    return ApiResponse.ok(result, "Job created successfully")


@controller.get("", public=True, summary="List and search jobs")
async def list_jobs(
    query: Annotated[SearchJobDto, Query()], query_bus: QueryBus = Inject(QueryBus)
):
    result = await query_bus.execute(
        ListJobsQuery(
            JobSearchParams(
                page=query.page,
                limit=query.limit,
                keyword=query.keyword,
                location=query.location,
                employment_type=query.employment_type,
                work_mode=query.work_mode,
                salary_min=query.salary_min,
                salary_max=query.salary_max,
                company_id=query.company_id,
                category_id=query.category_id,
                level=query.level,
                sort=query.sort,
                skill_ids=query.skill_ids,
            )
        )
    )
    return ApiResponse.ok(result.jobs, "Jobs retrieved successfully", _page_metadata(result))


# Declared before "/{id}" so "mine" is never captured as an id (same as Nest's order).
@controller.get(
    "/mine",
    permissions=[Permission.JOB_READ_OWN],
    summary="List current recruiter's own jobs, any status (Recruiter only)",
)
async def list_mine(
    me: CurrentUser,
    query: Annotated[ListMyJobsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(
        ListMyJobsQuery(
            me.id, ListMyJobsInput(page=query.page, limit=query.limit, status=query.status)
        )
    )
    return ApiResponse.ok(result.jobs, "My jobs retrieved successfully", _page_metadata(result))


@controller.get("/{id}", public=True, summary="Get job by ID")
async def get_by_id(id: str, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetJobQuery(id))
    return ApiResponse.ok(result, "Job retrieved successfully")


@controller.patch(
    "/{id}", permissions=[Permission.JOB_UPDATE], summary="Update job (Recruiter owner only)"
)
async def update(
    id: str, me: CurrentUser, dto: UpdateJobDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(UpdateJobCommand(me.id, id, dto.to_input()))
    return ApiResponse.ok(result, "Job updated successfully")


@controller.delete(
    "/{id}",
    permissions=[Permission.JOB_DELETE],
    status_code=204,
    summary="Delete job (Recruiter owner only)",
)
async def delete(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteJobCommand(me.id, id))
    return Response(status_code=204)


@controller.patch(
    "/{id}/close",
    permissions=[Permission.JOB_UPDATE],
    summary="Close job, stop accepting applications (Recruiter owner only)",
)
async def close(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CloseJobCommand(me.id, id))
    return ApiResponse.ok(result, "Job closed successfully")


@controller.patch(
    "/{id}/reopen",
    permissions=[Permission.JOB_UPDATE],
    summary="Reopen a closed job (Recruiter owner only)",
)
async def reopen(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(ReopenJobCommand(me.id, id))
    return ApiResponse.ok(result, "Job reopened successfully")
