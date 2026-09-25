"""ASGI request/correlation ID support."""

import logging
import time
from contextvars import ContextVar
from typing import Any
from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.routing import Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"
request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)
LOGGER = logging.getLogger("scale_model_collection.http")


class RequestIdMiddleware:
    """Accept a valid UUID request ID or generate a new correlation value."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _validated_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        context_token = request_id_context.set(request_id)
        started = time.monotonic()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                MutableHeaders(scope=message).append(REQUEST_ID_HEADER, request_id)
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_with_request_id)
            except Exception as exc:
                LOGGER.exception(
                    "unhandled API request failure",
                    extra={
                        "event": "http.request.failed",
                        "method": scope.get("method"),
                        "route": _safe_route(scope),
                        "status_code": 500,
                        "duration_ms": round((time.monotonic() - started) * 1000, 3),
                        "error_category": type(exc).__name__,
                    },
                )
                raise
            route = _safe_route(scope)
            # Health handlers already record dependency failures and the edge keeps failed probes.
            # Suppress their routine completion event at every status to avoid outage log storms.
            if route not in {"/health/live", "/health/ready"}:
                level = logging.ERROR if status_code >= 500 else logging.INFO
                LOGGER.log(
                    level,
                    "API request completed",
                    extra={
                        "event": "http.request.completed",
                        "method": scope.get("method"),
                        "route": route,
                        "status_code": status_code,
                        "duration_ms": round((time.monotonic() - started) * 1000, 3),
                    },
                )
        finally:
            request_id_context.reset(context_token)


def _validated_request_id(candidate: str | None) -> str:
    if candidate is not None:
        try:
            return str(UUID(candidate))
        except ValueError:
            pass
    return str(uuid4())


def _safe_route(scope: Scope) -> str:
    """Return a bounded route template, never a token-bearing raw URL."""

    route: Any = scope.get("route")
    template = getattr(route, "path", None)
    if isinstance(template, str) and 0 < len(template) <= 200:
        return template
    application: Any = scope.get("app")
    for candidate in getattr(application, "routes", ()):
        match, _ = candidate.matches(scope)
        candidate_path = getattr(candidate, "path", None)
        if match is Match.FULL and isinstance(candidate_path, str) and len(candidate_path) <= 200:
            return candidate_path
    return "unmatched"
