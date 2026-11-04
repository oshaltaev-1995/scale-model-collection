"""Owner-authenticated consent boundary for exact R7 compensation."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.r7_recovery import R7RecoveryError, R7RecoveryService
from scale_model_collection.storage import ObjectStorage

router = APIRouter(
    prefix="/api/v1/catalogue/review/r7-recovery",
    tags=["r7-recovery"],
)


class R7OwnerGrantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest: dict[str, object]
    action: Literal["execute", "resume", "extended_attempt"]
    nonce: UUID
    prior_event_map: dict[UUID, UUID] = Field(default_factory=dict, max_length=25)
    confirm_extended_batch: bool = False


class R7OwnerGrantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grant_id: UUID
    action: Literal["execute", "resume", "extended_attempt"]
    expires_at: str
    audit_correlation_id: UUID
    subject_count: int
    replayed: bool


class R7OwnerCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: UUID
    nonce: UUID


class R7OwnerCancelResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorization_id: UUID


def _service(request: Request) -> R7RecoveryService:
    database = cast(Database, request.app.state.database)
    return R7RecoveryService(
        database.sessions,
        cast(ObjectStorage, request.app.state.storage),
        cast(Settings, request.app.state.settings),
    )


def _error(exc: R7RecoveryError):  # type: ignore[no-untyped-def]
    if exc.code in {
        "owner_authenticated_grant_required",
        "owner_authority_denied",
        "owner_grant_stale",
    }:
        from scale_model_collection.auth import auth_error

        return auth_error("R7_RECOVERY_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    if exc.code in {
        "owner_grant_replay_conflict",
        "owner_grant_operation_consumed",
        "cancellation_replay_conflict",
        "cancellation_state_conflict",
        "manifest_idempotency_conflict",
        "resume_authorization_invalid",
        "resume_authorization_conflict",
        "recovery_attempts_exhausted",
    }:
        from scale_model_collection.auth import auth_error

        return auth_error("R7_RECOVERY_CONFLICT", status.HTTP_409_CONFLICT)
    from scale_model_collection.auth import auth_error

    return auth_error("R7_RECOVERY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)


@router.post("/grants", response_model=R7OwnerGrantResponse)
async def issue_owner_grant(
    request: Request,
    body: R7OwnerGrantRequest,
    auth: OwnerAdminUnsafeAuth,
) -> R7OwnerGrantResponse:
    try:
        grant = await _service(request).issue_owner_grant(
            body.manifest,
            authenticated_owner=auth,
            action=body.action,
            nonce=body.nonce,
            prior_event_map=body.prior_event_map,
            extended_batch_authorized=body.confirm_extended_batch,
        )
    except R7RecoveryError as exc:
        raise _error(exc) from exc
    return R7OwnerGrantResponse(
        grant_id=grant.grant_id,
        action=cast(Literal["execute", "resume", "extended_attempt"], grant.action),
        expires_at=grant.expires_at.isoformat(),
        audit_correlation_id=grant.audit_correlation_id,
        subject_count=grant.subject_count,
        replayed=grant.replayed,
    )


@router.post(
    "/events/{event_kind}/{event_id}/cancel",
    response_model=R7OwnerCancelResponse,
)
async def cancel_event(
    request: Request,
    event_kind: Literal["cleanup", "rollback"],
    event_id: UUID,
    body: R7OwnerCancelRequest,
    auth: OwnerAdminUnsafeAuth,
) -> R7OwnerCancelResponse:
    try:
        authorization_id = await _service(request).cancel_authenticated(
            event_id=event_id,
            event_kind=event_kind,
            authenticated_owner=auth,
            idempotency_key=body.idempotency_key,
            nonce=body.nonce,
        )
    except R7RecoveryError as exc:
        raise _error(exc) from exc
    return R7OwnerCancelResponse(authorization_id=authorization_id)
