"""Dependency-aware health endpoints."""

from typing import Literal

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from scale_model_collection.database import DatabaseHealth, SchemaNotReadyError

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    """Non-sensitive health response."""

    status: Literal["live", "ready", "not_ready"]


@router.get("/live", response_model=HealthResponse)
async def live(response: Response) -> HealthResponse:
    """Report that the application process can serve requests."""

    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="live")


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
async def ready(request: Request) -> HealthResponse | JSONResponse:
    """Report whether required foundation dependencies are available."""

    database: DatabaseHealth = request.app.state.database
    try:
        await database.check_readiness(
            expected_revision=request.app.state.supported_schema_revision,
            timeout_seconds=request.app.state.settings.health_readiness_timeout_seconds,
        )
    except OSError, SQLAlchemyError, SchemaNotReadyError, TimeoutError:
        request.app.state.logger.warning("readiness check failed")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready"},
            headers={"Cache-Control": "no-store"},
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"status": "ready"},
        headers={"Cache-Control": "no-store"},
    )
