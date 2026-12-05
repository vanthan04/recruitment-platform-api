from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.interview.application.commands.cancel_interview_command import (
    CancelInterviewCommand,
)
from app.modules.interview.application.commands.complete_interview_command import (
    CompleteInterviewCommand,
)
from app.modules.interview.application.commands.end_interview_session_command import (
    EndInterviewSessionCommand,
)
from app.modules.interview.application.commands.mark_interview_no_show_command import (
    MarkInterviewNoShowCommand,
)
from app.modules.interview.application.commands.reschedule_interview_command import (
    RescheduleInterviewCommand,
)
from app.modules.interview.application.commands.schedule_interview_command import (
    ScheduleInterviewCommand,
)
from app.modules.interview.application.commands.start_interview_session_command import (
    StartInterviewSessionCommand,
)
from app.modules.interview.application.queries.get_interview_query import GetInterviewQuery
from app.modules.interview.application.queries.get_room_join_info_query import (
    GetRoomJoinInfoQuery,
)
from app.modules.interview.application.queries.list_interview_sessions_query import (
    ListInterviewSessionsQuery,
)
from app.modules.interview.application.queries.list_interviews_by_application_query import (
    ListInterviewsByApplicationQuery,
)
from app.modules.interview.application.queries.list_my_interviews_query import (
    ListMyInterviewsQuery,
)
from app.modules.interview.presentation.dtos.interview_dtos import (
    ListInterviewsDto,
    RescheduleInterviewDto,
    ScheduleInterviewDto,
)

interview_controller = Controller("/interviews", tags=["interviews"])
controller = interview_controller


@controller.post(
    "",
    permissions=[Permission.INTERVIEW_CREATE],
    summary="Schedule an interview for a job application (Recruiter owner only)",
)
async def schedule(
    me: CurrentUser, dto: ScheduleInterviewDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(ScheduleInterviewCommand(me.id, dto.to_input()))
    return ApiResponse.ok(result, "Interview scheduled successfully")


# The routes below are open to any holder of INTERVIEW_READ (candidates and
# recruiters). Real access control is the participant check in each handler
# (candidate = application.userId, recruiter = job.postedById, both read from
# the DB). Starting/ending a session reuses INTERVIEW_READ on purpose: the seed
# only wires a *new* permission into a role's defaults on first run, so a
# dedicated permission would silently be missing on every existing database.


@controller.get(
    "",
    permissions=[Permission.INTERVIEW_READ],
    summary="List interviews I take part in, as candidate or job-owning recruiter (paginated)",
)
async def list_interviews(
    me: CurrentUser,
    query: Annotated[ListInterviewsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(
        ListMyInterviewsQuery(
            me.id, query.page, query.limit, query.status, query.upcoming, query.in_progress
        )
    )
    return ApiResponse.ok(
        result.interviews,
        "Interviews retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


# Declared before "/{id}" so "application" is not captured as an id.
@controller.get(
    "/application/{application_id}",
    permissions=[Permission.INTERVIEW_READ],
    summary="List interviews for a job application (candidate or recruiter owner)",
)
async def list_by_application(
    application_id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)
):
    result = await query_bus.execute(ListInterviewsByApplicationQuery(me.id, application_id))
    return ApiResponse.ok(result, "Interviews retrieved successfully")


@controller.get(
    "/{id}",
    permissions=[Permission.INTERVIEW_READ],
    summary="Get one interview (participants only)",
)
async def get_one(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetInterviewQuery(me.id, id))
    return ApiResponse.ok(result, "Interview retrieved successfully")


@controller.patch(
    "/{id}",
    permissions=[Permission.INTERVIEW_UPDATE],
    summary="Reschedule an interview (Recruiter owner only)",
)
async def reschedule(
    id: str,
    me: CurrentUser,
    dto: RescheduleInterviewDto,
    command_bus: CommandBus = Inject(CommandBus),
):
    result = await command_bus.execute(RescheduleInterviewCommand(me.id, id, dto.to_input()))
    return ApiResponse.ok(result, "Interview rescheduled successfully")


@controller.patch(
    "/{id}/cancel",
    permissions=[Permission.INTERVIEW_UPDATE],
    summary="Cancel an interview (Recruiter owner only)",
)
async def cancel(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CancelInterviewCommand(me.id, id))
    return ApiResponse.ok(result, "Interview cancelled successfully")


@controller.patch(
    "/{id}/complete",
    permissions=[Permission.INTERVIEW_UPDATE],
    summary="Mark an interview as completed (Recruiter owner only)",
)
async def complete(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CompleteInterviewCommand(me.id, id))
    return ApiResponse.ok(result, "Interview marked as completed")


@controller.patch(
    "/{id}/no-show",
    permissions=[Permission.INTERVIEW_UPDATE],
    summary="Mark the candidate as a no-show (Recruiter owner only)",
)
async def mark_no_show(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(MarkInterviewNoShowCommand(me.id, id))
    return ApiResponse.ok(result, "Interview marked as no-show")


@controller.get(
    "/{id}/sessions",
    permissions=[Permission.INTERVIEW_READ],
    summary="List sessions of an interview (participants only)",
)
async def list_sessions(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(ListInterviewSessionsQuery(me.id, id))
    return ApiResponse.ok(result, "Interview sessions retrieved successfully")


@controller.post(
    "/{id}/sessions",
    permissions=[Permission.INTERVIEW_READ],
    summary="Start a session of a pending interview (participants only)",
)
async def start_session(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(StartInterviewSessionCommand(me.id, id))
    return ApiResponse.ok(result, "Interview session started")


@controller.post(
    "/{id}/room/join",
    status_code=200,
    permissions=[Permission.INTERVIEW_READ],
    summary="Credentials for the interview video room (participants only, needs an open session)",
)
async def join_room(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetRoomJoinInfoQuery(me.id, id))
    return ApiResponse.ok(result.to_dict(), "Room credentials issued")


@controller.patch(
    "/{id}/sessions/{session_id}/end",
    permissions=[Permission.INTERVIEW_READ],
    summary="End a session (participants only)",
)
async def end_session(
    id: str, session_id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(EndInterviewSessionCommand(me.id, id, session_id))
    return ApiResponse.ok(result, "Interview session ended")
