"""Protected R7 Reviewer recommendations and Owner review context."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth, ReviewerUnsafeAuth
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.catalogue_display_names import catalogue_item_display_name
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AuditEvent,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7ReviewerRecommendation,
)
from scale_model_collection.r7_review import (
    R7_ACTIONABLE_REGISTRATION_VERSION,
    R7HistoricalReviewContext,
    R7ReviewContext,
    R7ReviewError,
    build_r7_historical_review_context,
    build_r7_review_context,
    current_recommendation,
    recommendation_history,
    record_reviewer_recommendation,
    verify_r7_candidate_objects,
)
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/catalogue/review/r7-candidates", tags=["r7-review"])
ReviewQueueState = Literal["pending", "decided", "all"]


class R7RecommendationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    outcome: Literal["recommend_approve", "recommend_reject", "needs_owner_review"]
    reason: str
    created_at: datetime
    current_for_context: bool


class R7OwnerDecisionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Literal["approved", "rejected"]
    reason: str | None
    created_at: datetime


class R7ReviewQueueItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    registration_id: UUID
    catalogue_media_id: UUID
    catalogue_item_id: UUID
    manufacturer: str
    name: str
    media_status: str
    content_kind: str
    created_at: datetime
    actionable: bool
    blocker: str | None
    preview_url: str | None
    recommendation: R7RecommendationResponse | None


class R7ReviewQueueResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[R7ReviewQueueItemResponse]
    next_cursor: str | None
    page_size: int
    total: int


class R7ReviewDetailResponse(R7ReviewQueueItemResponse):
    review_fingerprint: str | None
    byte_size: int
    width: int
    height: int
    attribution_required: bool
    public_attribution: str | None
    technical_qa: str
    factual_visual_qa: str
    reference_count: int
    recommendation_allowed: bool
    owner_decision_allowed: bool
    history: list[R7RecommendationResponse]
    owner_decision: R7OwnerDecisionResponse | None


class R7RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_fingerprint: str = Field(min_length=64, max_length=64)
    outcome: Literal["recommend_approve", "recommend_reject", "needs_owner_review"]
    # Keep the transport bounded while allowing surrounding/collapsed whitespace; the service
    # enforces the authoritative 1..1000 limit after Unicode-safe normalization.
    reason: str = Field(min_length=1, max_length=4096)


class R7RecommendationWriteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation: R7RecommendationResponse
    replayed: bool


def _review_exception(exc: R7ReviewError):  # type: ignore[no-untyped-def]
    if exc.code == "review_not_found":
        return auth_error("R7_REVIEW_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if exc.code in {"reviewer_authority_denied", "owner_scope_denied"}:
        return auth_error("R7_REVIEW_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    if exc.code in {
        "recommendation_reason_invalid",
        "recommendation_outcome_invalid",
        "review_fingerprint_invalid",
    }:
        return auth_error("R7_REVIEW_INPUT_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    if exc.code in {"recommendation_conflict", "recommendation_replay_conflict"}:
        return auth_error("R7_REVIEW_CONFLICT", status.HTTP_409_CONFLICT)
    return auth_error("R7_REVIEW_STALE", status.HTTP_409_CONFLICT)


def _fingerprint(value: str) -> bytes:
    try:
        decoded = bytes.fromhex(value)
    except ValueError as exc:
        raise auth_error("R7_REVIEW_INPUT_INVALID", 422) from exc
    if len(decoded) != 32:
        raise auth_error("R7_REVIEW_INPUT_INVALID", 422)
    return decoded


def _encode_cursor(created_at: datetime, registration_id: UUID, state: ReviewQueueState) -> str:
    payload = {
        "created_at": created_at.astimezone(UTC).isoformat(),
        "id": str(registration_id),
        "state": state,
        "v": 1,
    }
    return (
        base64.urlsafe_b64encode(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        )
        .decode()
        .rstrip("=")
    )


def _decode_cursor(value: str, state: ReviewQueueState) -> tuple[datetime, UUID]:
    if not value or len(value) > 1024:
        raise auth_error("R7_REVIEW_CURSOR_INVALID", 422)
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        payload = json.loads(raw)
        if (
            not isinstance(payload, dict)
            or type(payload.get("v")) is not int
            or payload["v"] != 1
            or payload.get("state") != state
            or type(payload.get("created_at")) is not str
            or type(payload.get("id")) is not str
        ):
            raise ValueError
        created_at = datetime.fromisoformat(payload["created_at"])
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError
        registration_id = UUID(payload["id"])
    except (OverflowError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise auth_error("R7_REVIEW_CURSOR_INVALID", 422) from exc
    return created_at.astimezone(UTC), registration_id


def _blocker(_error: R7ReviewError) -> str:
    # Protected users need an actionable state, not raw internal graph diagnostics.
    return "evidence_changed"


def _recommendation_response(
    row: R7ReviewerRecommendation,
    *,
    current_fingerprint: bytes | None,
) -> R7RecommendationResponse:
    return R7RecommendationResponse(
        id=row.id,
        outcome=row.outcome,
        reason=row.reason,
        created_at=row.created_at,
        current_for_context=(
            current_fingerprint is not None and row.review_fingerprint == current_fingerprint
        ),
    )


def _preview_url(
    request: Request, item_id: UUID, media_id: UUID, has_thumbnail: bool
) -> str | None:
    if not has_thumbnail:
        return None
    return str(
        request.app.url_path_for(
            "catalogue_timeline_preview",
            catalogue_item_id=str(item_id),
            catalogue_media_id=str(media_id),
        )
    )


async def _queue_item(
    *,
    request: Request,
    auth: ReviewerAuth,
    registration: R7CandidateRegistrationOperation,
    media: CatalogueMedia,
    item: CatalogueItem,
    manufacturer: CatalogueManufacturer,
    has_thumbnail: bool,
    session: DBSession,
) -> R7ReviewQueueItemResponse:
    context: R7ReviewContext | None = None
    blocker = None
    if media.processing_status == "pending_review":
        try:
            context = await build_r7_review_context(session, registration_id=registration.id)
        except R7ReviewError as exc:
            blocker = _blocker(exc)
    recommendation = await current_recommendation(session, registration.id)
    return R7ReviewQueueItemResponse(
        registration_id=registration.id,
        catalogue_media_id=media.id,
        catalogue_item_id=item.id,
        manufacturer=manufacturer.name,
        name=catalogue_item_display_name(item, auth.user.preferred_locale),
        media_status=media.processing_status,
        content_kind=media.content_kind,
        created_at=media.created_at,
        actionable=context is not None and context.actionable,
        blocker=blocker,
        preview_url=_preview_url(request, item.id, media.id, has_thumbnail),
        recommendation=(
            _recommendation_response(
                recommendation,
                current_fingerprint=context.fingerprint if context is not None else None,
            )
            if recommendation is not None
            else None
        ),
    )


async def _owner_decision(
    session: DBSession,
    media_id: UUID,
) -> R7OwnerDecisionResponse | None:
    event = await session.scalar(
        select(AuditEvent)
        .where(
            AuditEvent.resource_type == "catalogue_media",
            AuditEvent.resource_id == media_id,
            AuditEvent.action.in_(("catalogue_media.approved", "catalogue_media.rejected")),
        )
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(1)
    )
    if event is None:
        return None
    reason = event.metadata_json.get("r7_decision_reason")
    return R7OwnerDecisionResponse(
        outcome="approved" if event.action.endswith("approved") else "rejected",
        reason=reason if isinstance(reason, str) else None,
        created_at=event.created_at,
    )


@router.get("", response_model=R7ReviewQueueResponse)
async def list_r7_review_candidates(
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    state: Annotated[ReviewQueueState, Query()] = "pending",
    cursor: Annotated[str | None, Query(max_length=1024)] = None,
    page_size: Annotated[int, Query(ge=1, le=50)] = 24,
) -> R7ReviewQueueResponse:
    filters = [
        R7CandidateRegistrationOperation.operation_version == R7_ACTIONABLE_REGISTRATION_VERSION,
        R7CandidateRegistrationOperation.state == "registered",
        R7CandidateRegistrationOperation.catalogue_media_id == CatalogueMedia.id,
    ]
    if state == "pending":
        filters.append(CatalogueMedia.processing_status == "pending_review")
    elif state == "decided":
        filters.append(CatalogueMedia.processing_status.in_(("approved", "rejected")))
    statement = (
        select(
            R7CandidateRegistrationOperation,
            CatalogueMedia,
            CatalogueItem,
            CatalogueManufacturer,
        )
        .join(
            CatalogueMedia, CatalogueMedia.id == R7CandidateRegistrationOperation.catalogue_media_id
        )
        .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .where(*filters)
        .order_by(
            CatalogueMedia.created_at.desc(),
            R7CandidateRegistrationOperation.id.desc(),
        )
    )
    if cursor is not None:
        boundary_at, boundary_id = _decode_cursor(cursor, state)
        statement = statement.where(
            or_(
                CatalogueMedia.created_at < boundary_at,
                and_(
                    CatalogueMedia.created_at == boundary_at,
                    R7CandidateRegistrationOperation.id < boundary_id,
                ),
            )
        )
    rows = (await session.execute(statement.limit(page_size + 1))).all()
    page_rows = rows[:page_size]
    media_ids = [media.id for _registration, media, _item, _manufacturer in page_rows]
    thumbnail_ids = set(
        await session.scalars(
            select(CatalogueMediaDerivative.catalogue_media_id).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(media_ids),
                CatalogueMediaDerivative.kind == "thumbnail",
            )
        )
    )
    items = [
        await _queue_item(
            request=request,
            auth=auth,
            registration=registration,
            media=media,
            item=item,
            manufacturer=manufacturer,
            has_thumbnail=media.id in thumbnail_ids,
            session=session,
        )
        for registration, media, item, manufacturer in page_rows
    ]
    total = int(
        await session.scalar(
            select(func.count())
            .select_from(R7CandidateRegistrationOperation)
            .join(
                CatalogueMedia,
                CatalogueMedia.id == R7CandidateRegistrationOperation.catalogue_media_id,
            )
            .where(*filters)
        )
        or 0
    )
    next_cursor = None
    if len(rows) > page_size and page_rows:
        last_registration, last_media, _item, _manufacturer = page_rows[-1]
        next_cursor = _encode_cursor(last_media.created_at, last_registration.id, state)
    return R7ReviewQueueResponse(
        items=items,
        next_cursor=next_cursor,
        page_size=page_size,
        total=total,
    )


async def _detail(
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    registration_id: UUID,
) -> R7ReviewDetailResponse:
    context: R7ReviewContext | None = None
    historical: R7HistoricalReviewContext | None = None
    blocker: str | None = None
    try:
        context = await build_r7_review_context(session, registration_id=registration_id)
    except R7ReviewError as exc:
        try:
            historical = await build_r7_historical_review_context(
                session, registration_id=registration_id
            )
        except R7ReviewError:
            raise _review_exception(exc) from exc
    if context is not None and not context.actionable:
        historical = await build_r7_historical_review_context(
            session, registration_id=registration_id
        )
        context = None

    if context is not None:
        try:
            await verify_r7_candidate_objects(
                context,
                storage=cast(ObjectStorage, request.app.state.storage),
                settings=cast(Settings, request.app.state.settings),
            )
        except R7ReviewError as exc:
            blocker = _blocker(exc)

    if context is not None:
        current_item = context.item
        current_media = context.media
        current_derivatives = context.derivatives
        technical_qa = context.technical_qa.outcome
        factual_qa = context.factual_qa.outcome
        reference_count = len(context.eligibility.reference_rows)
        authorized_owner_user_id = context.job.authorized_owner_user_id
        resolved_registration_id = context.registration.id
    else:
        if historical is None:
            raise auth_error("R7_REVIEW_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        current_item = historical.item
        current_media = historical.media
        current_derivatives = historical.derivatives
        technical_qa = historical.technical_qa.outcome
        factual_qa = historical.factual_qa.outcome
        reference_count = historical.reference_count
        authorized_owner_user_id = historical.job.authorized_owner_user_id
        resolved_registration_id = historical.registration.id
    manufacturer = await session.get(CatalogueManufacturer, current_item.manufacturer_id)
    if manufacturer is None:
        raise auth_error("R7_REVIEW_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    history = await recommendation_history(session, registration_id)
    current = await current_recommendation(session, registration_id)
    current_fingerprint = context.fingerprint if context is not None and blocker is None else None
    has_thumbnail = any(value.kind == "thumbnail" for value in current_derivatives)
    recommendation = (
        _recommendation_response(current, current_fingerprint=current_fingerprint)
        if current is not None
        else None
    )
    actionable = context is not None and context.actionable and blocker is None
    return R7ReviewDetailResponse(
        registration_id=resolved_registration_id,
        catalogue_media_id=current_media.id,
        catalogue_item_id=current_item.id,
        manufacturer=manufacturer.name,
        name=catalogue_item_display_name(current_item, auth.user.preferred_locale),
        media_status=current_media.processing_status,
        content_kind=current_media.content_kind,
        created_at=current_media.created_at,
        actionable=actionable,
        blocker=blocker,
        preview_url=_preview_url(request, current_item.id, current_media.id, has_thumbnail),
        recommendation=recommendation,
        review_fingerprint=(
            current_fingerprint.hex() if actionable and current_fingerprint is not None else None
        ),
        byte_size=current_media.byte_size or 0,
        width=current_media.width or 0,
        height=current_media.height or 0,
        attribution_required=current_media.attribution_required,
        public_attribution=current_media.public_attribution,
        technical_qa=technical_qa,
        factual_visual_qa=factual_qa,
        reference_count=reference_count,
        recommendation_allowed=auth.user.is_catalogue_reviewer and actionable,
        owner_decision_allowed=(
            auth.user.is_owner_admin and auth.user.id == authorized_owner_user_id and actionable
        ),
        history=[
            _recommendation_response(row, current_fingerprint=current_fingerprint)
            for row in history
        ],
        owner_decision=await _owner_decision(session, current_media.id),
    )


@router.get("/{registration_id}", response_model=R7ReviewDetailResponse)
async def get_r7_review_candidate(
    registration_id: UUID,
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
) -> R7ReviewDetailResponse:
    return await _detail(request, auth, session, registration_id)


@router.post(
    "/{registration_id}/recommendations",
    response_model=R7RecommendationWriteResponse,
)
async def create_r7_recommendation(
    registration_id: UUID,
    payload: R7RecommendationRequest,
    request: Request,
    auth: ReviewerUnsafeAuth,
    session: DBSession,
) -> R7RecommendationWriteResponse:
    if not auth.user.is_catalogue_reviewer:
        raise auth_error("R7_REVIEW_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    try:
        async with session.begin():
            result = await record_reviewer_recommendation(
                session,
                storage=cast(ObjectStorage, request.app.state.storage),
                settings=cast(Settings, request.app.state.settings),
                registration_id=registration_id,
                reviewer_user_id=auth.user.id,
                expected_review_fingerprint=_fingerprint(payload.review_fingerprint),
                outcome=payload.outcome,
                reason=payload.reason,
            )
        return R7RecommendationWriteResponse(
            recommendation=_recommendation_response(
                result.recommendation,
                current_fingerprint=result.recommendation.review_fingerprint,
            ),
            replayed=result.replayed,
        )
    except R7ReviewError as exc:
        raise _review_exception(exc) from exc
