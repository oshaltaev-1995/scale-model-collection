"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from scale_model_collection.api.auth import router as auth_router
from scale_model_collection.api.collections import router as collections_router
from scale_model_collection.api.health import router as health_router
from scale_model_collection.api.history import router as history_router
from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database, DatabaseHealth
from scale_model_collection.logging import configure_logging
from scale_model_collection.request_id import RequestIdMiddleware


def create_app(
    settings: Settings | None = None,
    database: DatabaseHealth | None = None,
) -> FastAPI:
    """Build an application from explicit or environment-loaded dependencies."""

    resolved_settings = settings or get_settings()
    resolved_database = database or Database(resolved_settings.database_url.get_secret_value())
    logger = configure_logging(
        level=resolved_settings.log_level,
        use_json=bool(resolved_settings.log_json),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info("application started")
        try:
            yield
        finally:
            await resolved_database.dispose()
            logger.info("application stopped")

    app = FastAPI(
        title="Scale Model Collection API",
        version="0.1.0",
        debug=resolved_settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.database = resolved_database
    app.state.logger = logger
    app.add_middleware(RequestIdMiddleware)

    @app.exception_handler(RequestValidationError)
    async def safe_validation_error(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": {"code": "REQUEST_INVALID"}},
        )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(collections_router)
    app.include_router(history_router)
    return app
