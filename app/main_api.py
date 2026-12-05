"""API entrypoint.

    uvicorn --factory app.main_api:create_app --host 0.0.0.0 --port 8080

One worker per container: cron jobs run in-process, and several workers would
each run them (the same single-process assumption as the NestJS API).
"""

from __future__ import annotations

from fastapi import FastAPI

from app.bootstrap import create_api_app


def create_app() -> FastAPI:
    return create_api_app()
