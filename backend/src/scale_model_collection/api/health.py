"""Dependency-aware health endpoints."""

from typing import Literal

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from scale_model_collection.database import DatabaseHealth

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    """Non-sensitive health response."""

    status: Literal["live", "ready", "not_ready"]


@router.get("/live", response_model=HealthResponse)
async def live() -> HealthResponse:
    """Report that the application process can serve requests."""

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
        await database.check_connection()
    except OSError, SQLAlchemyError, TimeoutError:
        request.app.state.logger.warning("readiness check failed")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready"},
        )
    return HealthResponse(status="ready")
