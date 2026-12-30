"""Phase 3 valuation, disposition, history, archive, and recovery API."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.collections import (
    HistoricalDate,
    ItemResponse,
    StrictRequest,
    _check_departure_date,
    _clean_optional,
    _date_from_columns,
    _date_values,
    _owned_item,
    _owner_item_response,
    _request_id,
)
from scale_model_collection.api.exchange_offers import retire_listing
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.collection_domain import LIFECYCLE_FOR_DISPOSITION
from scale_model_collection.collection_item_recovery import (
    RECOVERY_PERIOD,
    DeletionPurpose,
    deletion_purpose,
    enqueue_collection_item_purge,
    purge_intent_key,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Acquisition,
    BackgroundJob,
    CollectionItem,
    CustomEvent,
    Disposition,
    JobStatus,
    LifecycleStatus,
    PackagingRecord,
    Valuation,
)
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1", tags=["history"])

DispositionKindValue = Literal["sale", "exchange", "gift", "lost", "disposed", "other"]
CustomEventTypeValue = Literal[
    "restoration", "repair", "defect", "replaced_part", "provenance", "note", "other"
]


class ValuationWrite(StrictRequest):
    date: HistoricalDate
    amount: Decimal = Field(ge=0, max_digits=20, decimal_places=4)
    currency: str = Field(min_length=3, max_length=3)
    source: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("source", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class ValuationCorrection(ValuationWrite):
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class VoidCommand(StrictRequest):
    reason: str = Field(min_length=1, max_length=500)
    confirmed: Literal[True] = True

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class ValuationResponse(BaseModel):
    id: UUID
    collection_item_id: UUID
    date: HistoricalDate
    amount: Decimal
    currency: str
    source: str | None
    notes: str | None
    supersedes_valuation_id: UUID | None
    voided_at: datetime | None
    void_reason: str | None
    created_at: datetime
    is_current: bool


class DispositionWrite(StrictRequest):
    kind: DispositionKindValue
    date: HistoricalDate
    amount: Decimal | None = Field(default=None, ge=0, max_digits=20, decimal_places=4)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    counterparty: str | None = Field(default=None, max_length=300)
    channel: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=50_000)
    correction_of_id: UUID | None = None
    confirmed: Literal[True]

    @field_validator("currency", "counterparty", "channel", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_money(self) -> DispositionWrite:
        if (self.amount is None) != (self.currency is None):
            raise ValueError("amount and currency must be supplied together")
        if self.currency:
            self.currency = self.currency.upper()
        if self.kind != "sale" and self.amount is not None:
            raise ValueError("only sale records proceeds")
        return self


class DispositionResponse(BaseModel):
    id: UUID
    collection_item_id: UUID
    kind: str
    date: HistoricalDate
    amount: Decimal | None
    currency: str | None
    counterparty: str | None
    channel: str | None
    notes: str | None
    prior_holding_role: str
    correction_of_id: UUID | None
    voided_at: datetime | None
    void_reason: str | None
    created_at: datetime


class ConfirmCommand(StrictRequest):
    confirmed: Literal[True]


class EmptyCommand(StrictRequest):
    pass


class SoftDeleteCommand(StrictRequest):
    confirmed: Literal[True]
    purpose: DeletionPurpose
    deletion_generation_id: UUID
    expected_previous_deletion_generation_id: UUID | None
    expected_item_updated_at: datetime

    @field_validator("expected_item_updated_at")
    @classmethod
    def require_aware_revision(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("expected_item_updated_at must include a timezone")
        return value

    @model_validator(mode="after")
    def require_new_generation(self) -> SoftDeleteCommand:
        if self.deletion_generation_id == self.expected_previous_deletion_generation_id:
            raise ValueError("deletion_generation_id must be new")
        return self


class DeletedItemCommand(StrictRequest):
    confirmed: Literal[True]
    deletion_generation_id: UUID | None
    expected_deleted_at: datetime

    @field_validator("confirmed", mode="before")
    @classmethod
    def require_confirmation(cls, value: object) -> object:
        if value is not True:
            raise ValueError("explicit confirmation required")
        return value

    @field_validator("expected_deleted_at")
    @classmethod
    def require_aware_deleted_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("expected_deleted_at must include a timezone")
        return value


class CustomEventWrite(StrictRequest):
    event_type: CustomEventTypeValue
    date: HistoricalDate
    title: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("title", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class CustomEventUpdate(StrictRequest):
    event_type: CustomEventTypeValue | None = None
    date: HistoricalDate | None = None
    title: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("title", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def require_date_when_supplied(self) -> CustomEventUpdate:
        if "date" in self.model_fields_set and self.date is None:
            raise ValueError("date cannot be null")
        return self


class CustomEventResponse(BaseModel):
    id: UUID
    collection_item_id: UUID
    event_type: str
    date: HistoricalDate
    title: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class TimelineEntry(BaseModel):
    kind: Literal["acquisition", "packaging", "valuation", "disposition", "custom_event"]
    source_id: UUID
    event_type: str
    date: HistoricalDate | None
    status: Literal["active", "voided", "superseded"]
    title: str | None = None
    notes: str | None = None
    amount: Decimal | None = None
    currency: str | None = None
    created_at: datetime


def _valuation_response(row: Valuation, current_ids: set[UUID]) -> ValuationResponse:
    return ValuationResponse(
        id=row.id,
        collection_item_id=row.collection_item_id,
        date=cast(HistoricalDate, _date_from_columns(row, "valued")),
        amount=row.amount,
        currency=row.currency,
        source=row.source,
        notes=row.notes,
        supersedes_valuation_id=row.supersedes_valuation_id,
        voided_at=row.voided_at,
        void_reason=row.void_reason,
        created_at=row.created_at,
        is_current=row.id in current_ids,
    )


def _current_valuation_ids(rows: list[Valuation]) -> set[UUID]:
    superseded = {
        row.supersedes_valuation_id for row in rows if row.supersedes_valuation_id is not None
    }
    candidates = [row for row in rows if row.voided_at is None and row.id not in superseded]
    current: dict[str, Valuation] = {}

    def key(row: Valuation) -> tuple[date, datetime, str]:
        boundary = row.valued_end or row.valued_start or date.min
        return boundary, row.created_at, str(row.id)

    for row in candidates:
        existing = current.get(row.currency)
        if existing is None or key(row) > key(existing):
            current[row.currency] = row
    return {row.id for row in current.values()}


async def _valuation_rows(
    session: AsyncSession, owner_user_id: UUID, item_id: UUID
) -> list[Valuation]:
    return list(
        (
            await session.execute(
                select(Valuation)
                .where(
                    Valuation.collection_item_id == item_id,
                    Valuation.owner_user_id == owner_user_id,
                )
                .order_by(Valuation.created_at, Valuation.id)
            )
        )
        .scalars()
        .all()
    )


async def _owned_valuation(
    session: AsyncSession,
    owner_user_id: UUID,
    item_id: UUID,
    valuation_id: UUID,
    *,
    lock: bool = False,
) -> Valuation:
    statement = select(Valuation).where(
        Valuation.id == valuation_id,
        Valuation.collection_item_id == item_id,
        Valuation.owner_user_id == owner_user_id,
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


def _new_valuation(
    *,
    item_id: UUID,
    owner_user_id: UUID,
    payload: ValuationWrite,
    supersedes: UUID | None = None,
) -> Valuation:
    return Valuation(
        collection_item_id=item_id,
        owner_user_id=owner_user_id,
        amount=payload.amount,
        currency=payload.currency,
        source=payload.source,
        notes=payload.notes,
        supersedes_valuation_id=supersedes,
        **_date_values(payload.date, "valued"),
    )


@router.get("/items/{item_id}/valuations", response_model=list[ValuationResponse])
async def list_valuations(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[ValuationResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = await _valuation_rows(session, auth.user.id, item_id)
    current = _current_valuation_ids(rows)
    return [_valuation_response(row, current) for row in reversed(rows)]


@router.get("/items/{item_id}/valuations/current", response_model=list[ValuationResponse])
async def current_valuations(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[ValuationResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = await _valuation_rows(session, auth.user.id, item_id)
    current = _current_valuation_ids(rows)
    return [
        _valuation_response(row, current)
        for row in sorted(rows, key=lambda value: value.currency)
        if row.id in current
    ]


@router.post(
    "/items/{item_id}/valuations",
    response_model=ValuationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_valuation(
    item_id: UUID,
    payload: ValuationWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ValuationResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = _new_valuation(item_id=item_id, owner_user_id=auth.user.id, payload=payload)
        session.add(row)
        await session.flush()
        audit(
            session,
            action="valuation.created",
            target_user_id=auth.user.id,
            resource_type="valuation",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _valuation_response(row, {row.id})


@router.post(
    "/items/{item_id}/valuations/{valuation_id}/correct",
    response_model=ValuationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def correct_valuation(
    item_id: UUID,
    valuation_id: UUID,
    payload: ValuationCorrection,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ValuationResponse:
    try:
        async with session.begin():
            await _owned_item(session, auth.user.id, item_id, lock=True)
            previous = await _owned_valuation(
                session, auth.user.id, item_id, valuation_id, lock=True
            )
            superseder = await session.scalar(
                select(Valuation.id).where(
                    Valuation.supersedes_valuation_id == previous.id,
                    Valuation.collection_item_id == item_id,
                )
            )
            if previous.voided_at is not None or superseder is not None:
                raise auth_error("VALUATION_NOT_CURRENT", status.HTTP_409_CONFLICT)
            previous.voided_at = utcnow()
            previous.void_reason = payload.reason
            replacement = _new_valuation(
                item_id=item_id,
                owner_user_id=auth.user.id,
                payload=payload,
                supersedes=previous.id,
            )
            session.add(replacement)
            await session.flush()
            audit(
                session,
                action="valuation.corrected",
                target_user_id=auth.user.id,
                resource_type="valuation",
                resource_id=replacement.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except IntegrityError as exc:
        raise auth_error("VALUATION_NOT_CURRENT", status.HTTP_409_CONFLICT) from exc
    return _valuation_response(replacement, {replacement.id})


@router.post("/items/{item_id}/valuations/{valuation_id}/void", response_model=ValuationResponse)
async def void_valuation(
    item_id: UUID,
    valuation_id: UUID,
    payload: VoidCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ValuationResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_valuation(session, auth.user.id, item_id, valuation_id, lock=True)
        if row.voided_at is None:
            row.voided_at = utcnow()
            row.void_reason = payload.reason
            audit(
                session,
                action="valuation.voided",
                target_user_id=auth.user.id,
                resource_type="valuation",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    rows = await _valuation_rows(session, auth.user.id, item_id)
    return _valuation_response(row, _current_valuation_ids(rows))


def _disposition_response(row: Disposition) -> DispositionResponse:
    return DispositionResponse(
        id=row.id,
        collection_item_id=row.collection_item_id,
        kind=row.kind,
        date=cast(HistoricalDate, _date_from_columns(row, "occurred")),
        amount=row.amount,
        currency=row.currency,
        counterparty=row.counterparty,
        channel=row.channel,
        notes=row.notes,
        prior_holding_role=row.prior_holding_role,
        correction_of_id=row.correction_of_id,
        voided_at=row.voided_at,
        void_reason=row.void_reason,
        created_at=row.created_at,
    )


async def _owned_disposition(
    session: AsyncSession,
    owner_user_id: UUID,
    item_id: UUID,
    disposition_id: UUID,
    *,
    lock: bool = False,
) -> Disposition:
    statement = select(Disposition).where(
        Disposition.id == disposition_id,
        Disposition.collection_item_id == item_id,
        Disposition.owner_user_id == owner_user_id,
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


@router.get("/items/{item_id}/dispositions", response_model=list[DispositionResponse])
async def list_dispositions(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[DispositionResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = (
        await session.execute(
            select(Disposition)
            .where(
                Disposition.collection_item_id == item_id,
                Disposition.owner_user_id == auth.user.id,
            )
            .order_by(Disposition.created_at.desc(), Disposition.id.desc())
        )
    ).scalars()
    return [_disposition_response(row) for row in rows]


@router.post(
    "/items/{item_id}/disposition",
    response_model=DispositionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def dispose_item(
    item_id: UUID,
    payload: DispositionWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> DispositionResponse:
    try:
        async with session.begin():
            item = await _owned_item(session, auth.user.id, item_id, lock=True)
            if item.lifecycle_status != LifecycleStatus.OWNED:
                raise auth_error("ITEM_NOT_OWNED", status.HTTP_409_CONFLICT)
            if item.archived_at is not None:
                raise auth_error("ITEM_ARCHIVED", status.HTTP_409_CONFLICT)
            if payload.correction_of_id is not None:
                corrected = await _owned_disposition(
                    session, auth.user.id, item_id, payload.correction_of_id
                )
                if corrected.voided_at is None:
                    raise auth_error("DISPOSITION_CORRECTION_INVALID", status.HTTP_409_CONFLICT)
            active = await session.scalar(
                select(Disposition.id).where(
                    Disposition.collection_item_id == item_id,
                    Disposition.owner_user_id == auth.user.id,
                    Disposition.voided_at.is_(None),
                )
            )
            if active is not None:
                raise auth_error("DISPOSITION_ALREADY_ACTIVE", status.HTTP_409_CONFLICT)
            await _check_departure_date(session, item, payload.date)
            row = Disposition(
                collection_item_id=item.id,
                owner_user_id=auth.user.id,
                kind=payload.kind,
                amount=payload.amount,
                currency=payload.currency,
                counterparty=payload.counterparty,
                channel=payload.channel,
                notes=payload.notes,
                prior_holding_role=item.holding_role,
                correction_of_id=payload.correction_of_id,
                **_date_values(payload.date, "occurred"),
            )
            session.add(row)
            await retire_listing(session, item)
            item.lifecycle_status = LIFECYCLE_FOR_DISPOSITION[payload.kind]
            await session.flush()
            audit(
                session,
                action="disposition.created",
                target_user_id=auth.user.id,
                resource_type="disposition",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    except IntegrityError as exc:
        raise auth_error("DISPOSITION_ALREADY_ACTIVE", status.HTTP_409_CONFLICT) from exc
    return _disposition_response(row)


@router.post(
    "/items/{item_id}/dispositions/{disposition_id}/void",
    response_model=DispositionResponse,
)
async def void_disposition(
    item_id: UUID,
    disposition_id: UUID,
    payload: VoidCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> DispositionResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_disposition(session, auth.user.id, item_id, disposition_id, lock=True)
        if row.voided_at is None:
            active_id = await session.scalar(
                select(Disposition.id).where(
                    Disposition.collection_item_id == item_id,
                    Disposition.owner_user_id == auth.user.id,
                    Disposition.voided_at.is_(None),
                )
            )
            if active_id != row.id:
                raise auth_error("DISPOSITION_NOT_ACTIVE", status.HTTP_409_CONFLICT)
            row.voided_at = utcnow()
            row.void_reason = payload.reason
            item.lifecycle_status = LifecycleStatus.OWNED
            item.holding_role = row.prior_holding_role
            item.archived_at = None
            audit(
                session,
                action="disposition.voided",
                target_user_id=auth.user.id,
                resource_type="disposition",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
        elif item.lifecycle_status != LifecycleStatus.OWNED:
            raise auth_error("DISPOSITION_NOT_ACTIVE", status.HTTP_409_CONFLICT)
    return _disposition_response(row)


@router.post("/items/{item_id}/archive", response_model=ItemResponse)
async def archive_item(
    item_id: UUID,
    _payload: ConfirmCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        if item.lifecycle_status == LifecycleStatus.OWNED:
            raise auth_error("ARCHIVE_REQUIRES_FORMER_ITEM", status.HTTP_409_CONFLICT)
        if item.archived_at is None:
            item.archived_at = utcnow()
            audit(
                session,
                action="item.archived",
                target_user_id=auth.user.id,
                resource_type="collection_item",
                resource_id=item.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return await _owner_item_response(request, session, auth.user.id, item)


@router.post("/items/{item_id}/unarchive", response_model=ItemResponse)
async def unarchive_item(
    item_id: UUID,
    _payload: EmptyCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        if item.lifecycle_status == LifecycleStatus.OWNED:
            raise auth_error("ARCHIVE_REQUIRES_FORMER_ITEM", status.HTTP_409_CONFLICT)
        if item.archived_at is not None:
            item.archived_at = None
            audit(
                session,
                action="item.unarchived",
                target_user_id=auth.user.id,
                resource_type="collection_item",
                resource_id=item.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return await _owner_item_response(request, session, auth.user.id, item)


@router.post("/items/{item_id}/soft-delete", response_model=ItemResponse)
async def soft_delete_item(
    item_id: UUID,
    payload: SoftDeleteCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True, include_deleted=True)
        current_purpose = deletion_purpose(item)
        if item.deleted_at is not None:
            if (
                item.deletion_generation_id == payload.deletion_generation_id
                and current_purpose == payload.purpose
            ):
                return await _owner_item_response(request, session, auth.user.id, item)
            raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
        if (
            item.updated_at != payload.expected_item_updated_at
            or item.deletion_generation_id != payload.expected_previous_deletion_generation_id
        ):
            raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
        await _delete_locked_item(session, request, auth, item, payload)
    return await _owner_item_response(request, session, auth.user.id, item)


async def _delete_locked_item(
    session: AsyncSession,
    request: Request,
    auth: UnsafeAuth,
    item: CollectionItem,
    payload: SoftDeleteCommand,
) -> None:
    settings = cast(Settings, request.app.state.settings)
    if payload.purpose == "mistaken_entry":
        if item.lifecycle_status != LifecycleStatus.OWNED or item.archived_at is not None:
            raise auth_error("MISTAKEN_ENTRY_REQUIRES_OWNED", status.HTTP_409_CONFLICT)
    elif item.archived_at is None or item.lifecycle_status == LifecycleStatus.OWNED:
        raise auth_error("DELETE_REQUIRES_ARCHIVE", status.HTTP_409_CONFLICT)

    intent_key = purge_intent_key(
        item.id,
        generation_id=payload.deletion_generation_id,
    )
    known_generation = await session.scalar(
        select(BackgroundJob.id).where(
            BackgroundJob.kind == "purge_collection_item",
            BackgroundJob.idempotency_key == intent_key,
        )
    )
    if known_generation is not None:
        raise auth_error("DELETION_GENERATION_REUSED", status.HTTP_409_CONFLICT)

    now = utcnow()
    await retire_listing(session, item)
    item.deleted_at = now
    item.purge_after = now + RECOVERY_PERIOD
    item.deletion_generation_id = payload.deletion_generation_id
    enqueue_collection_item_purge(
        session,
        settings=settings,
        item_id=item.id,
        owner_user_id=auth.user.id,
        generation_id=payload.deletion_generation_id,
        purpose=payload.purpose,
        deleted_at=now,
        purge_after=item.purge_after,
    )
    audit(
        session,
        action="item.soft_deleted",
        target_user_id=auth.user.id,
        resource_type="collection_item",
        resource_id=item.id,
        request_id=_request_id(request),
        actor_user_id=auth.user.id,
        metadata={
            "purpose": payload.purpose,
            "deletion_generation_id": str(payload.deletion_generation_id),
        },
    )


@router.post("/items/{item_id}/purge", status_code=status.HTTP_202_ACCEPTED)
async def purge_deleted_item(
    item_id: UUID,
    payload: DeletedItemCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    """Close recovery and advance only this generation's existing, encrypted cleanup job."""
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True, include_deleted=True)
        if (
            item.deleted_at != payload.expected_deleted_at
            or item.deletion_generation_id != payload.deletion_generation_id
            or item.purge_after is None
            or deletion_purpose(item) is None
        ):
            raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
        now = utcnow()
        if item.purge_after <= now:
            return
        key = purge_intent_key(
            item.id,
            generation_id=item.deletion_generation_id,
            legacy_deleted_at=item.deleted_at,
        )
        job_id = await session.scalar(
            update(BackgroundJob)
            .where(
                BackgroundJob.kind == "purge_collection_item",
                BackgroundJob.idempotency_key == key,
                BackgroundJob.payload_encrypted.is_not(None),
                BackgroundJob.status.in_([JobStatus.QUEUED, JobStatus.RETRY_WAIT]),
            )
            .values(run_after=now)
            .returning(BackgroundJob.id)
        )
        if job_id is None:
            raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
        item.purge_after = now
        audit(
            session,
            action="item.purge_requested",
            target_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=item.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
            metadata={"job_id": str(job_id)},
        )


@router.post("/items/{item_id}/restore", response_model=ItemResponse)
async def restore_deleted_item(
    item_id: UUID,
    payload: DeletedItemCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True, include_deleted=True)
        if item.deleted_at is None:
            if (
                payload.deletion_generation_id is not None
                and item.deletion_generation_id == payload.deletion_generation_id
            ):
                return await _owner_item_response(request, session, auth.user.id, item)
            raise auth_error("ITEM_NOT_DELETED", status.HTTP_409_CONFLICT)
        if (
            item.deleted_at != payload.expected_deleted_at
            or item.deletion_generation_id != payload.deletion_generation_id
        ):
            raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
        await _restore_locked_item(session, request, auth, item)
    return await _owner_item_response(request, session, auth.user.id, item)


async def _restore_locked_item(
    session: AsyncSession, request: Request, auth: UnsafeAuth, item: CollectionItem
) -> None:
    if item.purge_after is None:
        raise auth_error("ITEM_STATE_STALE", status.HTTP_409_CONFLICT)
    now = utcnow()
    if item.purge_after <= now:
        raise auth_error("RECOVERY_WINDOW_EXPIRED", status.HTTP_409_CONFLICT)
    current_purpose = deletion_purpose(item)
    intent_key = purge_intent_key(
        item.id,
        generation_id=item.deletion_generation_id,
        legacy_deleted_at=item.deleted_at,
    )
    await session.execute(
        update(BackgroundJob)
        .where(
            BackgroundJob.kind == "purge_collection_item",
            BackgroundJob.idempotency_key == intent_key,
            BackgroundJob.status.in_([JobStatus.QUEUED, JobStatus.RETRY_WAIT]),
        )
        .values(
            status=JobStatus.SUCCEEDED,
            completed_at=now,
            payload_encrypted=None,
            last_error_summary=None,
        )
    )
    item.deleted_at = None
    item.purge_after = None
    audit(
        session,
        action="item.restored",
        target_user_id=auth.user.id,
        resource_type="collection_item",
        resource_id=item.id,
        request_id=_request_id(request),
        actor_user_id=auth.user.id,
        metadata={
            "purpose": current_purpose or "legacy_unknown",
            "deletion_generation_id": (
                str(item.deletion_generation_id)
                if item.deletion_generation_id is not None
                else None
            ),
        },
    )


def _custom_event_response(row: CustomEvent) -> CustomEventResponse:
    return CustomEventResponse(
        id=row.id,
        collection_item_id=row.collection_item_id,
        event_type=row.event_type,
        date=cast(HistoricalDate, _date_from_columns(row, "occurred")),
        title=row.title,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _owned_custom_event(
    session: AsyncSession,
    owner_user_id: UUID,
    item_id: UUID,
    event_id: UUID,
    *,
    lock: bool = False,
) -> CustomEvent:
    statement = select(CustomEvent).where(
        CustomEvent.id == event_id,
        CustomEvent.collection_item_id == item_id,
        CustomEvent.owner_user_id == owner_user_id,
        CustomEvent.voided_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


@router.get("/items/{item_id}/custom-events", response_model=list[CustomEventResponse])
async def list_custom_events(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[CustomEventResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = (
        await session.execute(
            select(CustomEvent)
            .where(
                CustomEvent.collection_item_id == item_id,
                CustomEvent.owner_user_id == auth.user.id,
                CustomEvent.voided_at.is_(None),
            )
            .order_by(
                CustomEvent.occurred_start.nulls_last(), CustomEvent.created_at, CustomEvent.id
            )
        )
    ).scalars()
    return [_custom_event_response(row) for row in rows]


@router.post(
    "/items/{item_id}/custom-events",
    response_model=CustomEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_custom_event(
    item_id: UUID,
    payload: CustomEventWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CustomEventResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = CustomEvent(
            collection_item_id=item_id,
            owner_user_id=auth.user.id,
            event_type=payload.event_type,
            title=payload.title,
            notes=payload.notes,
            **_date_values(payload.date, "occurred"),
        )
        session.add(row)
        await session.flush()
        audit(
            session,
            action="custom_event.created",
            target_user_id=auth.user.id,
            resource_type="custom_event",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _custom_event_response(row)


@router.patch("/items/{item_id}/custom-events/{event_id}", response_model=CustomEventResponse)
async def update_custom_event(
    item_id: UUID,
    event_id: UUID,
    payload: CustomEventUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CustomEventResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_custom_event(session, auth.user.id, item_id, event_id, lock=True)
        values = payload.model_dump(exclude_unset=True)
        if "date" in values:
            values.pop("date")
            for key, value in _date_values(payload.date, "occurred").items():
                setattr(row, key, value)
        for key, value in values.items():
            setattr(row, key, value)
        audit(
            session,
            action="custom_event.updated",
            target_user_id=auth.user.id,
            resource_type="custom_event",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _custom_event_response(row)


@router.delete("/items/{item_id}/custom-events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_custom_event(
    item_id: UUID,
    event_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_custom_event(session, auth.user.id, item_id, event_id, lock=True)
        row.voided_at = utcnow()
        audit(
            session,
            action="custom_event.removed",
            target_user_id=auth.user.id,
            resource_type="custom_event",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )


def _timeline_date_key(value: HistoricalDate | None) -> tuple[bool, date, date]:
    if value is None or value.precision == "unknown" or value.start is None:
        return True, date.max, date.max
    return False, value.start, value.end or value.start


@router.get("/items/{item_id}/timeline", response_model=list[TimelineEntry])
async def item_timeline(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[TimelineEntry]:
    await _owned_item(session, auth.user.id, item_id)
    acquisition = await session.scalar(
        select(Acquisition).where(
            Acquisition.collection_item_id == item_id,
            Acquisition.owner_user_id == auth.user.id,
        )
    )
    packaging = list(
        (
            await session.execute(
                select(PackagingRecord).where(
                    PackagingRecord.collection_item_id == item_id,
                    PackagingRecord.owner_user_id == auth.user.id,
                )
            )
        )
        .scalars()
        .all()
    )
    valuations = await _valuation_rows(session, auth.user.id, item_id)
    dispositions = list(
        (
            await session.execute(
                select(Disposition).where(
                    Disposition.collection_item_id == item_id,
                    Disposition.owner_user_id == auth.user.id,
                )
            )
        )
        .scalars()
        .all()
    )
    custom_events = list(
        (
            await session.execute(
                select(CustomEvent).where(
                    CustomEvent.collection_item_id == item_id,
                    CustomEvent.owner_user_id == auth.user.id,
                )
            )
        )
        .scalars()
        .all()
    )
    entries: list[TimelineEntry] = []
    if acquisition:
        entries.append(
            TimelineEntry(
                kind="acquisition",
                source_id=acquisition.id,
                event_type=acquisition.acquisition_type,
                date=_date_from_columns(acquisition, "date"),
                status="active",
                notes=acquisition.notes,
                amount=acquisition.price,
                currency=acquisition.currency,
                created_at=acquisition.created_at,
            )
        )
    for packaging_record in packaging:
        entries.append(
            TimelineEntry(
                kind="packaging",
                source_id=packaging_record.id,
                event_type=packaging_record.presence,
                date=_date_from_columns(packaging_record, "acquired"),
                status="voided" if packaging_record.voided_at else "active",
                title=packaging_record.description,
                notes=packaging_record.notes,
                amount=packaging_record.acquisition_price,
                currency=packaging_record.currency,
                created_at=packaging_record.created_at,
            )
        )
    superseded = {
        row.supersedes_valuation_id for row in valuations if row.supersedes_valuation_id is not None
    }
    for valuation in valuations:
        valuation_status: Literal["active", "voided", "superseded"] = "active"
        if valuation.id in superseded:
            valuation_status = "superseded"
        elif valuation.voided_at is not None:
            valuation_status = "voided"
        entries.append(
            TimelineEntry(
                kind="valuation",
                source_id=valuation.id,
                event_type="valuation",
                date=_date_from_columns(valuation, "valued"),
                status=valuation_status,
                title=valuation.source,
                notes=valuation.notes,
                amount=valuation.amount,
                currency=valuation.currency,
                created_at=valuation.created_at,
            )
        )
    for disposition in dispositions:
        entries.append(
            TimelineEntry(
                kind="disposition",
                source_id=disposition.id,
                event_type=disposition.kind,
                date=_date_from_columns(disposition, "occurred"),
                status="voided" if disposition.voided_at else "active",
                title=disposition.counterparty,
                notes=disposition.notes,
                amount=disposition.amount,
                currency=disposition.currency,
                created_at=disposition.created_at,
            )
        )
    for custom_event in custom_events:
        entries.append(
            TimelineEntry(
                kind="custom_event",
                source_id=custom_event.id,
                event_type=custom_event.event_type,
                date=_date_from_columns(custom_event, "occurred"),
                status="voided" if custom_event.voided_at else "active",
                title=custom_event.title,
                notes=custom_event.notes,
                created_at=custom_event.created_at,
            )
        )
    kind_order = {
        "acquisition": 0,
        "packaging": 1,
        "valuation": 2,
        "custom_event": 3,
        "disposition": 4,
    }
    entries.sort(
        key=lambda entry: (
            *_timeline_date_key(entry.date),
            entry.created_at.astimezone(UTC),
            kind_order[entry.kind],
            str(entry.source_id),
        )
    )
    return entries
