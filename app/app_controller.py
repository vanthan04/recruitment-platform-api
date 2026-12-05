from __future__ import annotations

from app.common.controller import Controller
from app.common.database.database import Database
from app.common.dtos.api_response import ApiResponse
from app.common.exceptions.http_exception import ServiceUnavailableException
from app.common.guards.guards import Inject
from app.common.module import Module

app_controller = Controller("/healthcheck", tags=["app"])


@app_controller.get(
    "",
    public=True,
    summary="Readiness check: confirms the API can actually reach its database",
)
async def check(db: Database = Inject(Database)):
    try:
        await db.ping()
    except Exception:
        # No detail in the response: this endpoint is unauthenticated (load
        # balancer / orchestrator probes) and must not hand out infrastructure details.
        raise ServiceUnavailableException("Database is not reachable") from None
    return ApiResponse.ok(None, "Service is up and running")


app_module = Module(name="app", controllers=[app_controller])
