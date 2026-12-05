from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.dtos.page_options import PageOptionsDto
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.application.application.commands.add_application_note_command import (
    AddApplicationNoteCommand,
)
from app.modules.application.application.commands.apply_job_command import ApplyJobCommand
from app.modules.application.application.commands.delete_application_note_command import (
    DeleteApplicationNoteCommand,
)
from app.modules.application.application.commands.set_application_starred_command import (
    SetApplicationStarredCommand,
)
from app.modules.application.application.commands.update_application_status_command import (
    UpdateApplicationStatusCommand,
)
from app.modules.application.application.commands.withdraw_application_command import (
    WithdrawApplicationCommand,
)
from app.modules.application.application.queries.get_application_status_history_query import (
    GetApplicationStatusHistoryQuery,
)
from app.modules.application.application.queries.get_job_stats_query import GetJobStatsQuery
from app.modules.application.application.queries.list_application_notes_query import (
    ListApplicationNotesQuery,
)
from app.modules.application.application.queries.list_applications_by_job_query import (
    ListApplicationsByJobQuery,
)
from app.modules.application.application.queries.list_my_applications_query import (
    ListMyApplicationsQuery,
)
from app.modules.application.presentation.dtos.application_dtos import (
    AddApplicationNoteDto,
    ApplyJobDto,
    SetApplicationStarredDto,
    UpdateApplicationStatusDto,
)

job_application_controller = Controller("/job-applications", tags=["job-applications"])
controller = job_application_controller


def _page_metadata(result) -> dict:  # type: ignore[no-untyped-def]
    return {"total": result.total, "page": result.page, "limit": result.limit}


@controller.post(
    "", permissions=[Permission.APPLICATION_CREATE], summary="Apply for a job (Candidate only)"
)
async def apply(me: CurrentUser, dto: ApplyJobDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(ApplyJobCommand(me.id, dto.to_input()))
    return ApiResponse.ok(result, "Application submitted successfully")


@controller.get(
    "/my-applications",
    permissions=[Permission.APPLICATION_READ_OWN],
    summary="List my applications (Candidate only)",
)
async def list_my_applications(
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListMyApplicationsQuery(me.id, query.page, query.limit))
    return ApiResponse.ok(
        result.applications, "Applications retrieved successfully", _page_metadata(result)
    )


@controller.get(
    "/job/{job_id}",
    permissions=[Permission.APPLICATION_READ],
    summary="List applications for a specific job (Recruiter owner only)",
)
async def list_by_job(
    job_id: str,
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(
        ListApplicationsByJobQuery(me.id, job_id, query.page, query.limit)
    )
    return ApiResponse.ok(
        result.applications, "Applications retrieved successfully", _page_metadata(result)
    )


@controller.get(
    "/job/{job_id}/stats",
    permissions=[Permission.APPLICATION_READ],
    summary="Get application stats + view count for a job (Recruiter owner only)",
)
async def get_job_stats(job_id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetJobStatsQuery(me.id, job_id))
    return ApiResponse.ok(result, "Job stats retrieved successfully")


# Both roles can call this: gated on APPLICATION_READ_OWN (not the recruiter-only
# APPLICATION_READ) because the handler allows either the candidate who owns the
# application or the recruiter who owns the job; RECRUITER is granted
# APPLICATION_READ_OWN too (prisma/seed.ts) for this route.
@controller.get(
    "/{id}/history",
    permissions=[Permission.APPLICATION_READ_OWN],
    summary="View the status change history of an application "
    "(Candidate owner or Recruiter owner only)",
)
async def get_status_history(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetApplicationStatusHistoryQuery(me.id, id))
    return ApiResponse.ok(result, "Application status history retrieved successfully")


@controller.patch(
    "/{id}/withdraw",
    permissions=[Permission.APPLICATION_WITHDRAW_OWN],
    summary="Withdraw a pending application (Candidate owner only)",
)
async def withdraw(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(WithdrawApplicationCommand(me.id, id))
    return ApiResponse.ok(result, "Application withdrawn successfully")


@controller.patch(
    "/{id}/status",
    permissions=[Permission.APPLICATION_UPDATE],
    summary="Update application status (Recruiter owner only)",
)
async def update_status(
    id: str,
    me: CurrentUser,
    dto: UpdateApplicationStatusDto,
    command_bus: CommandBus = Inject(CommandBus),
):
    result = await command_bus.execute(
        UpdateApplicationStatusCommand(me.id, id, dto.status, dto.note)
    )
    return ApiResponse.ok(result, "Application status updated successfully")


# ── Recruiter-private review data: internal notes and a star ──────────────
# APPLICATION_READ / APPLICATION_UPDATE are recruiter-only permissions; the
# handlers additionally require the caller to be this job's poster. The
# candidate can never read any of this.


@controller.get(
    "/{id}/notes",
    permissions=[Permission.APPLICATION_READ],
    summary="List the internal notes on an application, newest first (Recruiter owner only)",
)
async def list_notes(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(ListApplicationNotesQuery(me.id, id))
    return ApiResponse.ok(result, "Application notes retrieved successfully")


@controller.post(
    "/{id}/notes",
    permissions=[Permission.APPLICATION_UPDATE],
    summary="Add an internal note to an application (Recruiter owner only)",
)
async def add_note(
    id: str,
    me: CurrentUser,
    dto: AddApplicationNoteDto,
    command_bus: CommandBus = Inject(CommandBus),
):
    result = await command_bus.execute(AddApplicationNoteCommand(me.id, id, dto.content))
    return ApiResponse.ok(result, "Note added successfully")


@controller.delete(
    "/{id}/notes/{note_id}",
    permissions=[Permission.APPLICATION_UPDATE],
    summary="Delete an internal note (Recruiter owner only)",
)
async def delete_note(
    id: str, note_id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)
):
    await command_bus.execute(DeleteApplicationNoteCommand(me.id, id, note_id))
    # 200 with a null body, not 204: same as NestJS.
    return ApiResponse.ok(None, "Note deleted successfully")


@controller.patch(
    "/{id}/star",
    permissions=[Permission.APPLICATION_UPDATE],
    summary="Star or unstar an application (Recruiter owner only)",
)
async def set_starred(
    id: str,
    me: CurrentUser,
    dto: SetApplicationStarredDto,
    command_bus: CommandBus = Inject(CommandBus),
):
    result = await command_bus.execute(SetApplicationStarredCommand(me.id, id, dto.starred))
    return ApiResponse.ok(result, "Star updated successfully")
