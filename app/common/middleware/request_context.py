"""Request id, access log and security headers (pino-http + helmet in the NestJS API).

Pure ASGI middleware (not ``BaseHTTPMiddleware``) so the request-id
ContextVar is visible to the handlers and exception handlers of the same
request.
"""

from __future__ import annotations

import logging
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.common.config.logging import request_id_var

REQUEST_ID_HEADER = "x-request-id"

access_logger = logging.getLogger("http")

# helmet() defaults that matter for a JSON API.
_SECURITY_HEADERS = {
    "content-security-policy": (
        "default-src 'self';base-uri 'self';font-src 'self' https: data:;"
        "form-action 'self';frame-ancestors 'self';img-src 'self' data:;object-src 'none';"
        "script-src 'self';script-src-attr 'none';style-src 'self' https: 'unsafe-inline';"
        "upgrade-insecure-requests"
    ),
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    "origin-agent-cluster": "?1",
    "referrer-policy": "no-referrer",
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "x-content-type-options": "nosniff",
    "x-dns-prefetch-control": "off",
    "x-download-options": "noopen",
    "x-frame-options": "SAMEORIGIN",
    "x-permitted-cross-domain-policies": "none",
    "x-xss-protection": "0",
}


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, *, healthcheck_path: str, docs_prefix: str) -> None:
        self.app = app
        self.healthcheck_path = healthcheck_path
        self.docs_prefix = docs_prefix

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        forwarded = headers.get(REQUEST_ID_HEADER.encode())
        request_id = forwarded.decode("latin-1") if forwarded else str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)

        path: str = scope.get("path", "")
        is_docs = path.startswith(self.docs_prefix)
        status_holder: dict[str, int] = {}
        started = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
                mutable = MutableHeaders(scope=message)
                mutable[REQUEST_ID_HEADER] = request_id
                for name, value in _SECURITY_HEADERS.items():
                    # Swagger UI loads its bundle from a CDN; keep CSP off the docs pages.
                    if is_docs and name == "content-security-policy":
                        continue
                    mutable.setdefault(name, value)
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_wrapper)
            except Exception as exc:
                # Unhandled errors would otherwise reach Starlette's outermost
                # ServerErrorMiddleware, outside this request's context (no
                # request id, no envelope). Answer them here instead.
                if "status" in status_holder:
                    raise
                from starlette.requests import Request

                from app.common.filters.exception_handlers import handle_exception

                response = await handle_exception(Request(scope), exc)
                await response(scope, receive, send_wrapper)
        finally:
            if path != self.healthcheck_path:
                status = status_holder.get("status", 500)
                log = access_logger.error if status >= 500 else access_logger.info
                log(
                    "request completed",
                    extra={
                        "req": {"id": request_id, "method": scope.get("method"), "url": path},
                        "res": {"statusCode": status},
                        "responseTime": round((time.perf_counter() - started) * 1000),
                    },
                )
            request_id_var.reset(token)
