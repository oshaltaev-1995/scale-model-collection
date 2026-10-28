"""Owner-authorized durable selective Catalogue publication batches."""

from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth
from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_batch_publication import (
    BATCH_PUBLICATION_JOB_KIND,
    BatchPublicationRequestItem,
    batch_publication_request_fingerprint,
)
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    JobStatus,
)
from scale_model_collection.security import encrypt_job_payload, utcnow

router = APIRouter(
    prefix="/api/v1/catalogue/review/illustrations/items/batch-publications",
    tags=["catalogue-illustration-review"],
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BatchPublicationCreateItem(StrictRequest):
    item_id: UUID
    expected_publication_fingerprint: str = Field(min_length=64, max_length=64)

    @field_validator("expected_publication_fingerprint")
    @classmethod
    def valid_fingerprint(cls, value: str) -> str:
        try:
            decoded = bytes.fromhex(value)
        except ValueError as exc:
            raise ValueError("invalid fingerprint") from exc
        if len(decoded) != 32:
            raise ValueError("invalid fingerprint")
        return value.lower()


class BatchPublicationCreateRequest(StrictRequest):
    idempotency_key: UUID
    items: list[BatchPublicationCreateItem] = Field(min_length=1, max_length=20)

    @field_validator("items")
    @classmethod
    def unique_items(
        cls, value: list[BatchPublicationCreateItem]
    ) -> list[BatchPublicationCreateItem]:
        if len({item.item_id for item in value}) != len(value):
            raise ValueError("duplicate item")
        return value


class BatchPublicationItemResponse(BaseModel):
    item_id: UUID
    ordinal: int
    name: str
    manufacturer_name: str
    execution_state: Literal["queued", "running", "verifying", "completed"]
    result: Literal["success", "skipped", "stale", "blocked", "failed"] | None
    outcome_code: str | None
    blockers: list[str]
    attempt_count: int
    publication_id: UUID | None
    verified: bool


class BatchPublicationResponse(BaseModel):
    id: UUID
    status: Literal["queued", "running", "completed", "failed"]
    item_count: int
    completed_items: int
    success: int
    skipped: int
    stale: int
    blocked: int
    failed: int
    failure_code: str | None
    created_at: str
    started_at: str | None
    completed_at: str | None
    items: list[BatchPublicationItemResponse]


class BatchPublicationHistoryResponse(BaseModel):
    items: list[BatchPublicationResponse]
    page: int
    page_size: int
    total: int


async def _batch_response(
    session: DBSession,
    batch: CatalogueMediaBatchPublication,
    *,
    locale: str,
) -> BatchPublicationResponse:
    return (await _batch_responses(session, [batch], locale=locale))[0]


async def _batch_responses(
    session: DBSession,
    batches: list[CatalogueMediaBatchPublication],
    *,
    locale: str,
) -> list[BatchPublicationResponse]:
    if not batches:
        return []
    rows = (
        await session.execute(
            select(
                CatalogueMediaBatchPublicationItem,
                CatalogueItem,
                CatalogueManufacturer.name,
            )
            .join(
                CatalogueItem,
                CatalogueItem.id == CatalogueMediaBatchPublicationItem.catalogue_item_id,
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .where(CatalogueMediaBatchPublicationItem.batch_id.in_([batch.id for batch in batches]))
            .order_by(
                CatalogueMediaBatchPublicationItem.batch_id,
                CatalogueMediaBatchPublicationItem.ordinal,
            )
        )
    ).all()
    rows_by_batch: dict[
        UUID,
        list[
            tuple[
                CatalogueMediaBatchPublicationItem,
                CatalogueItem,
                str,
            ]
        ],
    ] = {}
    for row, item, manufacturer_name in rows:
        rows_by_batch.setdefault(row.batch_id, []).append((row, item, manufacturer_name))
    responses: list[BatchPublicationResponse] = []
    for batch in batches:
        batch_rows = rows_by_batch.get(batch.id, [])
        completed_items = sum(
            row.execution_state == "completed" for row, _item, _maker in batch_rows
        )
        responses.append(
            BatchPublicationResponse(
                id=batch.id,
                status=batch.status,
                item_count=batch.item_count,
                completed_items=completed_items,
                success=batch.success_count,
                skipped=batch.skipped_count,
                stale=batch.stale_count,
                blocked=batch.blocked_count,
                failed=batch.failed_count,
                failure_code=batch.failure_code,
                created_at=batch.created_at.isoformat(),
                started_at=batch.started_at.isoformat() if batch.started_at else None,
                completed_at=batch.completed_at.isoformat() if batch.completed_at else None,
                items=[
                    BatchPublicationItemResponse(
                        item_id=row.catalogue_item_id,
                        ordinal=row.ordinal,
                        name=catalogue_item_display_name(item, locale),
                        manufacturer_name=manufacturer_name,
                        execution_state=row.execution_state,
                        result=row.result,
                        outcome_code=row.outcome_code,
                        blockers=list(row.blockers_json),
                        attempt_count=row.attempt_count,
                        publication_id=row.publication_id,
                        verified=row.verified_at is not None,
                    )
                    for row, item, manufacturer_name in batch_rows
                ],
            )
        )
    return responses


async def _load_batch(session: DBSession, batch_id: UUID) -> CatalogueMediaBatchPublication:
    batch = await session.get(CatalogueMediaBatchPublication, batch_id)
    if batch is None:
        raise auth_error("CATALOGUE_BATCH_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return batch


@router.post("", response_model=BatchPublicationResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_batch_publication(
    payload: BatchPublicationCreateRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> BatchPublicationResponse:
    requested = [
        BatchPublicationRequestItem(
            item_id=item.item_id,
            expected_publication_fingerprint=bytes.fromhex(item.expected_publication_fingerprint),
        )
        for item in payload.items
    ]
    request_fingerprint = batch_publication_request_fingerprint(requested)
    batch: CatalogueMediaBatchPublication | None = None
    try:
        async with session.begin():
            batch = await session.scalar(
                select(CatalogueMediaBatchPublication).where(
                    CatalogueMediaBatchPublication.owner_user_id == auth.user.id,
                    CatalogueMediaBatchPublication.idempotency_key == payload.idempotency_key,
                )
            )
            if batch is not None:
                if batch.request_fingerprint != request_fingerprint:
                    raise auth_error(
                        "CATALOGUE_BATCH_IDEMPOTENCY_CONFLICT",
                        status.HTTP_409_CONFLICT,
                    )
            else:
                locked_items = list(
                    await session.scalars(
                        select(CatalogueItem)
                        .where(CatalogueItem.id.in_([item.item_id for item in requested]))
                        .order_by(CatalogueItem.id)
                        .with_for_update()
                    )
                )
                if len(locked_items) != len(requested) or any(
                    item.merged_into_id is not None for item in locked_items
                ):
                    raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
                batch = CatalogueMediaBatchPublication(
                    id=uuid4(),
                    owner_user_id=auth.user.id,
                    idempotency_key=payload.idempotency_key,
                    request_fingerprint=request_fingerprint,
                    item_count=len(requested),
                    status="queued",
                )
                session.add(batch)
                session.add_all(
                    [
                        CatalogueMediaBatchPublicationItem(
                            id=uuid4(),
                            batch_id=batch.id,
                            catalogue_item_id=item.item_id,
                            ordinal=ordinal,
                            expected_publication_fingerprint=(
                                item.expected_publication_fingerprint
                            ),
                            execution_state="queued",
                        )
                        for ordinal, item in enumerate(requested, start=1)
                    ]
                )
                job_id = uuid4()
                settings = request.app.state.settings
                session.add(
                    BackgroundJob(
                        id=job_id,
                        kind=BATCH_PUBLICATION_JOB_KIND,
                        payload_encrypted=encrypt_job_payload(
                            {"batch_id": str(batch.id)},
                            job_id=str(job_id),
                            settings=settings,
                        ),
                        idempotency_key=f"catalogue-media-batch-publication:{batch.id}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=settings.worker_max_attempts,
                        run_after=utcnow(),
                    )
                )
                audit(
                    session,
                    action="catalogue_illustration.batch_authorized",
                    actor_user_id=auth.user.id,
                    target_user_id=None,
                    resource_type="catalogue_media_batch_publication",
                    resource_id=batch.id,
                    request_id=getattr(request.state, "request_id", None),
                    metadata={"item_count": len(requested)},
                )
    except IntegrityError:
        await session.rollback()
        batch = await session.scalar(
            select(CatalogueMediaBatchPublication).where(
                CatalogueMediaBatchPublication.owner_user_id == auth.user.id,
                CatalogueMediaBatchPublication.idempotency_key == payload.idempotency_key,
            )
        )
        if batch is None or batch.request_fingerprint != request_fingerprint:
            raise auth_error(
                "CATALOGUE_BATCH_IDEMPOTENCY_CONFLICT", status.HTTP_409_CONFLICT
            ) from None
    if batch is None:  # pragma: no cover - guarded by the transaction paths above.
        raise auth_error("CATALOGUE_BATCH_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    locale = requested_locale(request, auth.user.preferred_locale)
    return await _batch_response(session, batch, locale=locale)


@router.get("", response_model=BatchPublicationHistoryResponse)
async def batch_publication_history(
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
) -> BatchPublicationHistoryResponse:
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueMediaBatchPublication)))
        or 0
    )
    batches = list(
        await session.scalars(
            select(CatalogueMediaBatchPublication)
            .order_by(
                CatalogueMediaBatchPublication.created_at.desc(),
                CatalogueMediaBatchPublication.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    locale = requested_locale(request, auth.user.preferred_locale)
    return BatchPublicationHistoryResponse(
        items=await _batch_responses(session, batches, locale=locale),
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{batch_id}", response_model=BatchPublicationResponse)
async def get_batch_publication(
    batch_id: UUID,
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
) -> BatchPublicationResponse:
    batch = await _load_batch(session, batch_id)
    locale = requested_locale(request, auth.user.preferred_locale)
    return await _batch_response(session, batch, locale=locale)
