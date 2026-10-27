"""Item-centric Catalogue illustration review API."""

from __future__ import annotations

import asyncio
import re
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth
from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    catalogue_item_sort_expression,
    requested_locale,
)
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    approved_primary_rows,
)
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    active_decisions,
    cohort_readiness,
    current_selections,
    item_publication_readiness,
    latest_item_publications,
    publish_cohort,
    publish_item,
    revoke_item_publication,
    set_item_decision,
    unpublish_cohort,
)
from scale_model_collection.catalogue_presentation_groups import (
    CATALOGUE_PRESENTATION_GROUPS,
    PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
    PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
    PUBLIC_MANUFACTURER_GROUPS,
    public_manufacturer_group_predicate,
)
from scale_model_collection.catalogue_search import (
    catalogue_search_predicate,
    normalize_catalogue_search_text,
)
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaCohortPublication,
    CatalogueMediaDerivative,
    CatalogueSeries,
)
from scale_model_collection.storage import StorageError

router = APIRouter(
    prefix="/api/v1/catalogue/review/illustrations",
    tags=["catalogue-illustration-review"],
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IllustrationSelectionResponse(BaseModel):
    media_id: UUID
    attempt_id: UUID | None
    content_sha256: str
    selection_fingerprint: str
    processing_status: str
    thumbnail_url: str | None = None
    detail_url: str | None = None


class IllustrationDecisionResponse(BaseModel):
    id: UUID
    decision: Literal["suitable", "replacement_required"]
    comment: str | None
    decision_source: str
    reviewer_user_id: UUID | None
    source_ref: str | None
    selection_fingerprint: str


class IllustrationItemResponse(BaseModel):
    id: UUID
    name: str
    display_name_ru: str | None
    editorial_state: Literal["draft", "published", "archived"]
    article_number: str | None
    issue_number: str | None
    manufacturer_id: UUID
    manufacturer_name: str
    series_id: UUID | None
    series_name: str | None
    presentation_group: str | None
    review_state: Literal["no_image", "requires_review", "suitable", "replacement_required"]
    selection: IllustrationSelectionResponse | None
    decision: IllustrationDecisionResponse | None
    public_state: Literal["published", "withheld"]
    public_reason: str
    item_lock_version: int


class IllustrationReviewSummary(BaseModel):
    scope_kind: Literal["catalogue", "manufacturer", "series", "presentation_group"]
    scope_key: str | None
    search_applied: bool
    item_count: int
    suitable_count: int
    requires_review_count: int
    replacement_required_count: int
    no_image_count: int
    published_count: int


class IllustrationItemPage(BaseModel):
    items: list[IllustrationItemResponse]
    page: int
    page_size: int
    total: int
    summary: IllustrationReviewSummary
    cohort: dict[str, object] | None = None


class IllustrationItemDetail(IllustrationItemResponse):
    media_history: list[dict[str, object]]
    decision_history: list[IllustrationDecisionResponse]
    related_releases: list[dict[str, object]]


class IllustrationDecisionRequest(StrictRequest):
    expected_selection_fingerprint: str = Field(min_length=64, max_length=64)
    decision: Literal["suitable", "replacement_required"]
    comment: str | None = Field(default=None, max_length=2000)
    expected_item_lock_version: int = Field(ge=1)

    @field_validator("expected_selection_fingerprint")
    @classmethod
    def valid_fingerprint(cls, value: str) -> str:
        try:
            decoded = bytes.fromhex(value)
        except ValueError as exc:
            raise ValueError("invalid fingerprint") from exc
        if len(decoded) != 32:
            raise ValueError("invalid fingerprint")
        return value.lower()


class CohortResponse(BaseModel):
    scope_kind: Literal["manufacturer", "series", "presentation_group"]
    scope_key: str
    item_count: int
    ready_count: int
    missing_count: int
    requires_review_count: int
    replacement_required_count: int
    readiness_fingerprint: str
    ready: bool
    published: bool
    publication_state: Literal["unpublished", "active", "update_required", "revoked"]


class CohortPublishRequest(StrictRequest):
    expected_readiness_fingerprint: str = Field(min_length=64, max_length=64)

    @field_validator("expected_readiness_fingerprint")
    @classmethod
    def valid_fingerprint(cls, value: str) -> str:
        try:
            decoded = bytes.fromhex(value)
        except ValueError as exc:
            raise ValueError("invalid fingerprint") from exc
        if len(decoded) != 32:
            raise ValueError("invalid fingerprint")
        return value.lower()


class CohortUnpublishRequest(StrictRequest):
    reason: str = Field(min_length=1, max_length=1000)


class ItemPublishRequest(StrictRequest):
    expected_readiness_fingerprint: str = Field(min_length=64, max_length=64)

    @field_validator("expected_readiness_fingerprint")
    @classmethod
    def valid_fingerprint(cls, value: str) -> str:
        try:
            decoded = bytes.fromhex(value)
        except ValueError as exc:
            raise ValueError("invalid fingerprint") from exc
        if len(decoded) != 32:
            raise ValueError("invalid fingerprint")
        return value.lower()


class ItemRevokeRequest(StrictRequest):
    reason: str = Field(min_length=1, max_length=1000)


class ItemPublicationResponse(BaseModel):
    item_id: UUID
    ready: bool
    blockers: list[str]
    readiness_fingerprint: str
    selected_media_id: UUID | None
    published_media_id: UUID | None
    latest_event_number: int | None
    publication_state: Literal[
        "unpublished",
        "legacy_cohort",
        "active",
        "replacement_staged",
        "update_required",
        "revoked",
    ]
    public_projection_available: bool


def _error(exc: CatalogueIllustrationReviewError) -> HTTPException:
    statuses = {
        "CATALOGUE_ILLUSTRATION_SELECTION_MISSING": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_SELECTION_CHANGED": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_ITEM_CHANGED": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_SELECTION_INVALID": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_COHORT_NOT_READY": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_COHORT_STALE": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_ITEM_NOT_READY": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_ITEM_UNKNOWN": status.HTTP_404_NOT_FOUND,
        "CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN": status.HTTP_404_NOT_FOUND,
        "CATALOGUE_ILLUSTRATION_COHORT_NOT_PUBLISHED": status.HTTP_404_NOT_FOUND,
    }
    return auth_error(exc.code, statuses.get(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT))


def _decision_response(row: CatalogueItemMediaDecision) -> IllustrationDecisionResponse:
    return IllustrationDecisionResponse(
        id=row.id,
        decision=row.decision,
        comment=row.comment,
        decision_source=row.decision_source,
        reviewer_user_id=row.reviewer_user_id,
        source_ref=row.source_ref,
        selection_fingerprint=row.selection_fingerprint.hex(),
    )


async def _item_responses(
    request: Request,
    session: DBSession,
    rows: list[tuple[Any, ...]],
    *,
    locale: str,
) -> list[IllustrationItemResponse]:
    ids = [row[0].id for row in rows]
    selections = await current_selections(session, ids)
    decisions = await active_decisions(session, ids)
    item_publications = await latest_item_publications(session, ids)
    public_rows = await approved_primary_rows(session, ids, derivative_kind="thumbnail")
    storage = request.app.state.storage
    settings = request.app.state.settings
    group_by_item = {
        item_id: key
        for key, group in CATALOGUE_PRESENTATION_GROUPS.items()
        for item_id in group.item_ids
    }
    responses: list[IllustrationItemResponse] = []
    for item, manufacturer_name, series_name in rows:
        selection = selections.get(item.id)
        decision = decisions.get(item.id)
        if selection is None:
            review_state = "no_image"
        elif decision is None or decision.selection_fingerprint != selection.fingerprint:
            review_state = "requires_review"
        else:
            review_state = decision.decision
        thumbnail_url = detail_url = None
        if selection is not None:
            canonical_media_id = selection.media.duplicate_of_id or selection.media.id
            derivatives = (
                await session.execute(
                    select(
                        CatalogueMediaDerivative.kind, CatalogueMediaDerivative.storage_key
                    ).where(
                        CatalogueMediaDerivative.catalogue_media_id == canonical_media_id,
                        CatalogueMediaDerivative.kind.in_(("thumbnail", "detail")),
                    )
                )
            ).all()
            try:
                grants = await asyncio.gather(
                    *(
                        storage.create_read_grant(
                            key=storage_key,
                            expires_seconds=settings.s3_read_grant_seconds,
                        )
                        for _kind, storage_key in derivatives
                    )
                )
            except StorageError as exc:
                raise auth_error(
                    "MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
                ) from exc
            urls = {
                kind: grant.url for (kind, _key), grant in zip(derivatives, grants, strict=True)
            }
            thumbnail_url = urls.get("thumbnail")
            detail_url = urls.get("detail")
        public = item.id in public_rows
        if public:
            publication = item_publications.get(item.id)
            public_reason = (
                "item_publication_active"
                if publication is not None and publication.event_type == "published"
                else "complete_cohort_publication_active"
            )
        elif (
            publication := item_publications.get(item.id)
        ) is not None and publication.event_type == "revoked":
            public_reason = "item_publication_revoked"
        elif publication is not None:
            public_reason = "item_publication_update_required"
        elif selection is None:
            public_reason = "no_current_selection"
        elif review_state == "replacement_required":
            public_reason = "replacement_required"
        elif review_state == "requires_review":
            public_reason = "review_incomplete"
        elif selection.media.processing_status != "approved":
            public_reason = "selected_media_not_approved"
        else:
            public_reason = "no_matching_complete_cohort_publication"
        responses.append(
            IllustrationItemResponse(
                id=item.id,
                name=catalogue_item_display_name(item, locale),
                display_name_ru=item.display_name_ru,
                editorial_state=item.editorial_state,
                article_number=item.article_number,
                issue_number=item.issue_number,
                manufacturer_id=item.manufacturer_id,
                manufacturer_name=manufacturer_name,
                series_id=item.series_id,
                series_name=series_name,
                presentation_group=group_by_item.get(item.id),
                review_state=review_state,
                selection=(
                    IllustrationSelectionResponse(
                        media_id=selection.media.id,
                        attempt_id=selection.attempt_id,
                        content_sha256=(selection.media.content_sha256 or b"").hex(),
                        selection_fingerprint=selection.fingerprint.hex(),
                        processing_status=selection.media.processing_status,
                        thumbnail_url=thumbnail_url,
                        detail_url=detail_url,
                    )
                    if selection is not None
                    else None
                ),
                decision=_decision_response(decision) if decision is not None else None,
                public_state="published" if public else "withheld",
                public_reason=public_reason,
                item_lock_version=item.lock_version,
            )
        )
    return responses


@router.get("/items", response_model=IllustrationItemPage)
async def list_items(
    _auth: ReviewerAuth,
    request: Request,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=24)] = 24,
    manufacturer_id: UUID | None = None,
    manufacturer_group: Annotated[str | None, Query(max_length=80)] = None,
    series_id: UUID | None = None,
    presentation_group: str | None = None,
    review_state: Literal["no_image", "requires_review", "suitable", "replacement_required"]
    | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> IllustrationItemPage:
    predicates: list[ColumnElement[bool]] = [CatalogueItem.merged_into_id.is_(None)]
    if manufacturer_id:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    resolved_group_manufacturer_id: UUID | None = None
    if manufacturer_group is not None:
        if manufacturer_group not in PUBLIC_MANUFACTURER_GROUPS:
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        predicates.append(public_manufacturer_group_predicate(manufacturer_group))
        normalized_name = {
            PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI: "deagostini",
            PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM: "наш автопром",
        }.get(manufacturer_group)
        if normalized_name is not None:
            resolved_group_manufacturer_id = await session.scalar(
                select(CatalogueManufacturer.id).where(
                    CatalogueManufacturer.normalized_name == normalized_name
                )
            )
    if series_id:
        predicates.append(CatalogueItem.series_id == series_id)
    search_applied = bool(q and q.strip())
    if q and q.strip():
        try:
            normalized_query = normalize_catalogue_search_text(q)
        except ValueError as exc:
            raise auth_error(
                "CATALOGUE_QUERY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc
        predicates.append(catalogue_search_predicate(normalized_query))
    if presentation_group is not None:
        group = CATALOGUE_PRESENTATION_GROUPS.get(presentation_group)
        if group is None:
            raise auth_error("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN", status.HTTP_404_NOT_FOUND)
        predicates.append(CatalogueItem.id.in_(group.item_ids))
    locale = requested_locale(request, _auth.user.preferred_locale)
    rows = (
        await session.execute(
            select(CatalogueItem, CatalogueManufacturer.name, CatalogueSeries.name)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(*predicates)
            .order_by(
                CatalogueManufacturer.name,
                CatalogueSeries.name,
                CatalogueItem.issue_number,
                CatalogueItem.article_number,
                catalogue_item_sort_expression(locale),
                CatalogueItem.id,
            )
        )
    ).all()
    row_tuples = [tuple(row) for row in rows]
    if presentation_group is not None:
        ordinal = CATALOGUE_PRESENTATION_GROUPS[presentation_group].ordinal_by_item_id
        row_tuples.sort(key=lambda value: ordinal[value[0].id])
    else:

        def natural_issue_key(value: tuple[Any, ...]) -> tuple[object, ...]:
            item, manufacturer_name, series_name = value
            issue = (item.issue_number or "").strip()
            parts = tuple(
                (0, int(part)) if part.isdigit() else (1, part.casefold())
                for part in re.split(r"(\d+)", issue)
                if part
            )
            return (
                str(manufacturer_name).casefold(),
                str(series_name or "").casefold(),
                0 if issue and issue.isdigit() else 1 if issue else 2,
                parts,
                (item.article_number or "").casefold(),
                catalogue_item_display_name(item, locale).casefold(),
                str(item.id),
            )

        row_tuples.sort(key=natural_issue_key)
    summary_ids = [row[0].id for row in row_tuples]
    states = await _review_states(session, summary_ids)
    public_rows = await approved_primary_rows(session, summary_ids, derivative_kind="thumbnail")
    scope_kind: Literal["catalogue", "manufacturer", "series", "presentation_group"]
    scope_key: str | None
    if presentation_group is not None:
        scope_kind, scope_key = "presentation_group", presentation_group
    elif series_id is not None:
        scope_kind, scope_key = "series", str(series_id)
    elif (
        effective_manufacturer_id := manufacturer_id or resolved_group_manufacturer_id
    ) is not None:
        scope_kind, scope_key = "manufacturer", str(effective_manufacturer_id)
    else:
        scope_kind, scope_key = "catalogue", None
    summary = IllustrationReviewSummary(
        scope_kind=scope_kind,
        scope_key=scope_key,
        search_applied=search_applied,
        item_count=len(summary_ids),
        suitable_count=sum(state == "suitable" for state in states.values()),
        requires_review_count=sum(state == "requires_review" for state in states.values()),
        replacement_required_count=sum(
            state == "replacement_required" for state in states.values()
        ),
        no_image_count=sum(state == "no_image" for state in states.values()),
        published_count=len(public_rows),
    )
    if review_state is not None:
        row_tuples = [row for row in row_tuples if states[row[0].id] == review_state]
    total = len(row_tuples)
    start = (page - 1) * page_size
    projected = await _item_responses(
        request,
        session,
        row_tuples[start : start + page_size],
        locale=locale,
    )
    cohort = None
    if presentation_group is not None:
        cohort = await _cohort_response(session, "presentation_group", presentation_group)
    elif series_id is not None:
        cohort = await _cohort_response(session, "series", str(series_id))
    elif (
        effective_manufacturer_id := manufacturer_id or resolved_group_manufacturer_id
    ) is not None:
        cohort = await _cohort_response(session, "manufacturer", str(effective_manufacturer_id))
    return IllustrationItemPage(
        items=projected,
        page=page,
        page_size=page_size,
        total=total,
        summary=summary,
        cohort=cohort.model_dump() if cohort is not None else None,
    )


async def _review_states(
    session: DBSession, item_ids: list[UUID]
) -> dict[UUID, Literal["no_image", "requires_review", "suitable", "replacement_required"]]:
    selections = await current_selections(session, item_ids)
    decisions = await active_decisions(session, item_ids)
    result: dict[
        UUID, Literal["no_image", "requires_review", "suitable", "replacement_required"]
    ] = {}
    for item_id in item_ids:
        selection = selections.get(item_id)
        decision = decisions.get(item_id)
        if selection is None:
            result[item_id] = "no_image"
        elif decision is None or decision.selection_fingerprint != selection.fingerprint:
            result[item_id] = "requires_review"
        else:
            result[item_id] = cast(Literal["suitable", "replacement_required"], decision.decision)
    return result


@router.get("/items/{item_id}", response_model=IllustrationItemDetail)
async def item_detail(
    item_id: UUID, request: Request, _auth: ReviewerAuth, session: DBSession
) -> IllustrationItemDetail:
    row = (
        await session.execute(
            select(CatalogueItem, CatalogueManufacturer.name, CatalogueSeries.name)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(CatalogueItem.id == item_id, CatalogueItem.merged_into_id.is_(None))
        )
    ).one_or_none()
    if row is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    locale = requested_locale(request, _auth.user.preferred_locale)
    base = (await _item_responses(request, session, [tuple(row)], locale=locale))[0]
    media = (
        await session.scalars(
            select(CatalogueMedia)
            .where(CatalogueMedia.catalogue_item_id == item_id)
            .order_by(CatalogueMedia.created_at.desc())
        )
    ).all()
    decisions = (
        await session.scalars(
            select(CatalogueItemMediaDecision)
            .where(CatalogueItemMediaDecision.catalogue_item_id == item_id)
            .order_by(CatalogueItemMediaDecision.created_at.desc())
        )
    ).all()
    attempts = (
        await session.scalars(
            select(CatalogueIllustrationAttempt)
            .join(
                CatalogueIllustrationJob,
                CatalogueIllustrationJob.id == CatalogueIllustrationAttempt.illustration_job_id,
            )
            .join(
                CatalogueIllustrationItemPlan,
                CatalogueIllustrationItemPlan.illustration_job_id == CatalogueIllustrationJob.id,
            )
            .where(CatalogueIllustrationItemPlan.catalogue_item_id == item_id)
            .order_by(
                CatalogueIllustrationAttempt.illustration_job_id,
                CatalogueIllustrationAttempt.attempt_number,
            )
        )
    ).all()
    storage = request.app.state.storage
    settings = request.app.state.settings
    media_with_original = [value for value in media if value.original_storage_key]
    try:
        media_grants, attempt_grants = await asyncio.gather(
            asyncio.gather(
                *(
                    storage.create_read_grant(
                        key=value.original_storage_key,
                        expires_seconds=settings.s3_read_grant_seconds,
                    )
                    for value in media_with_original
                    if value.original_storage_key is not None
                )
            ),
            asyncio.gather(
                *(
                    storage.create_read_grant(
                        key=attempt.candidate_storage_key,
                        expires_seconds=settings.s3_read_grant_seconds,
                    )
                    for attempt in attempts
                )
            ),
        )
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    related = (
        await session.execute(
            select(CatalogueItem, CatalogueIllustrationJob.id)
            .join(
                CatalogueIllustrationItemPlan,
                CatalogueIllustrationItemPlan.catalogue_item_id == CatalogueItem.id,
            )
            .join(
                CatalogueIllustrationJob,
                CatalogueIllustrationJob.id == CatalogueIllustrationItemPlan.illustration_job_id,
            )
            .where(
                CatalogueIllustrationJob.id.in_(
                    select(CatalogueIllustrationItemPlan.illustration_job_id).where(
                        CatalogueIllustrationItemPlan.catalogue_item_id == item_id
                    )
                ),
                CatalogueItem.id != item_id,
            )
            .order_by(catalogue_item_sort_expression(locale), CatalogueItem.id)
        )
    ).all()
    return IllustrationItemDetail(
        **base.model_dump(),
        media_history=[
            {
                "source": "catalogue_media",
                "id": str(value.id),
                "status": value.processing_status,
                "content_sha256": value.content_sha256.hex() if value.content_sha256 else None,
                "is_primary": value.is_primary,
                "url": next(
                    (
                        grant.url
                        for candidate, grant in zip(media_with_original, media_grants, strict=True)
                        if candidate.id == value.id
                    ),
                    None,
                ),
                "created_at": value.created_at.isoformat(),
            }
            for value in media
        ]
        + [
            {
                "source": "illustration_attempt",
                "id": str(attempt.id),
                "illustration_job_id": str(attempt.illustration_job_id),
                "attempt_number": attempt.attempt_number,
                "content_sha256": attempt.candidate_checksum.hex(),
                "qa_recommendation": attempt.qa_recommendation,
                "url": grant.url,
                "created_at": attempt.created_at.isoformat(),
            }
            for attempt, grant in zip(attempts, attempt_grants, strict=True)
        ],
        decision_history=[_decision_response(value) for value in decisions],
        related_releases=[
            {
                "catalogue_item_id": str(related_item.id),
                "name": catalogue_item_display_name(related_item, locale),
                "illustration_job_id": str(job_id),
            }
            for related_item, job_id in related
        ],
    )


@router.put("/items/{item_id}/decision", response_model=IllustrationDecisionResponse)
async def decide_item(
    item_id: UUID,
    payload: IllustrationDecisionRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> IllustrationDecisionResponse:
    try:
        async with session.begin():
            row = await set_item_decision(
                session,
                item_id=item_id,
                expected_fingerprint=bytes.fromhex(payload.expected_selection_fingerprint),
                expected_item_lock_version=payload.expected_item_lock_version,
                decision=payload.decision,
                comment=payload.comment,
                reviewer_user_id=auth.user.id,
                decision_source="owner",
            )
            audit(
                session,
                action="catalogue_illustration.decision_recorded",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_item_media_decision",
                resource_id=row.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"catalogue_item_id": str(item_id), "decision": row.decision},
            )
        return _decision_response(row)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


async def _item_publication_response(session: DBSession, item_id: UUID) -> ItemPublicationResponse:
    readiness = await item_publication_readiness(session, item_id)
    latest = (await latest_item_publications(session, [item_id])).get(item_id)
    public_rows = await approved_primary_rows(session, [item_id], derivative_kind="thumbnail")
    public_projection_available = item_id in public_rows
    publication_state: Literal[
        "unpublished",
        "legacy_cohort",
        "active",
        "replacement_staged",
        "update_required",
        "revoked",
    ]
    if latest is None:
        publication_state = "legacy_cohort" if public_projection_available else "unpublished"
    elif latest.event_type == "revoked":
        publication_state = "revoked"
    elif not public_projection_available:
        publication_state = "update_required"
    elif latest.readiness_fingerprint == readiness.fingerprint:
        publication_state = "active"
    else:
        publication_state = "replacement_staged"
    return ItemPublicationResponse(
        item_id=item_id,
        ready=readiness.ready,
        blockers=list(readiness.blockers),
        readiness_fingerprint=readiness.publication_fingerprint.hex(),
        selected_media_id=readiness.selection.media.id if readiness.selection else None,
        published_media_id=(
            latest.catalogue_media_id
            if latest is not None and latest.event_type == "published"
            else None
        ),
        latest_event_number=latest.event_number if latest else None,
        publication_state=publication_state,
        public_projection_available=public_projection_available,
    )


@router.get("/items/{item_id}/publication", response_model=ItemPublicationResponse)
async def get_item_publication(
    item_id: UUID,
    _auth: ReviewerAuth,
    session: DBSession,
) -> ItemPublicationResponse:
    try:
        return await _item_publication_response(session, item_id)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


@router.post("/items/{item_id}/publication/publish", response_model=ItemPublicationResponse)
async def publish_item_publication(
    item_id: UUID,
    payload: ItemPublishRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemPublicationResponse:
    try:
        async with session.begin():
            event = await publish_item(
                session,
                item_id=item_id,
                expected_readiness_fingerprint=bytes.fromhex(
                    payload.expected_readiness_fingerprint
                ),
                publisher_user_id=auth.user.id,
            )
            audit(
                session,
                action="catalogue_illustration.item_published",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_media_item_publication",
                resource_id=event.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"catalogue_item_id": str(item_id)},
            )
        return await _item_publication_response(session, item_id)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


@router.post("/items/{item_id}/publication/revoke", response_model=ItemPublicationResponse)
async def revoke_item_publication_endpoint(
    item_id: UUID,
    payload: ItemRevokeRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemPublicationResponse:
    try:
        async with session.begin():
            event = await revoke_item_publication(
                session,
                item_id=item_id,
                revoker_user_id=auth.user.id,
                reason=payload.reason,
            )
            audit(
                session,
                action="catalogue_illustration.item_revoked",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_media_item_publication",
                resource_id=event.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"catalogue_item_id": str(item_id), "reason": payload.reason.strip()},
            )
        return await _item_publication_response(session, item_id)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


async def _cohort_response(session: DBSession, scope_kind: str, scope_key: str) -> CohortResponse:
    readiness = await cohort_readiness(session, scope_kind, scope_key)
    active_publication = await session.scalar(
        select(CatalogueMediaCohortPublication).where(
            CatalogueMediaCohortPublication.scope_kind == scope_kind,
            CatalogueMediaCohortPublication.scope_key == scope_key,
            CatalogueMediaCohortPublication.revoked_at.is_(None),
            CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
        )
    )
    exact_publication = (
        active_publication is not None
        and active_publication.item_count == len(readiness.item_ids)
        and active_publication.readiness_fingerprint == readiness.fingerprint
    )
    has_history = (
        active_publication is not None
        or await session.scalar(
            select(CatalogueMediaCohortPublication.id)
            .where(
                CatalogueMediaCohortPublication.scope_kind == scope_kind,
                CatalogueMediaCohortPublication.scope_key == scope_key,
                CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
            )
            .limit(1)
        )
        is not None
    )
    publication_state: Literal["unpublished", "active", "update_required", "revoked"]
    if exact_publication:
        publication_state = "active"
    elif active_publication is not None:
        publication_state = "update_required"
    elif has_history:
        publication_state = "revoked"
    else:
        publication_state = "unpublished"
    return CohortResponse(
        scope_kind=scope_kind,
        scope_key=scope_key,
        item_count=len(readiness.item_ids),
        ready_count=readiness.ready_count,
        missing_count=readiness.missing_count,
        requires_review_count=readiness.requires_review_count,
        replacement_required_count=readiness.replacement_required_count,
        readiness_fingerprint=readiness.fingerprint.hex(),
        ready=readiness.ready,
        published=exact_publication,
        publication_state=publication_state,
    )


@router.get("/cohorts/{scope_kind}/{scope_key}", response_model=CohortResponse)
async def get_cohort(
    scope_kind: Literal["manufacturer", "series", "presentation_group"],
    scope_key: str,
    _auth: ReviewerAuth,
    session: DBSession,
) -> CohortResponse:
    try:
        return await _cohort_response(session, scope_kind, scope_key)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


@router.post("/cohorts/{scope_kind}/{scope_key}/publish", response_model=CohortResponse)
async def publish(
    scope_kind: Literal["manufacturer", "series", "presentation_group"],
    scope_key: str,
    payload: CohortPublishRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> CohortResponse:
    try:
        async with session.begin():
            publication = await publish_cohort(
                session,
                scope_kind=scope_kind,
                scope_key=scope_key,
                expected_readiness_fingerprint=bytes.fromhex(
                    payload.expected_readiness_fingerprint
                ),
                publisher_user_id=auth.user.id,
            )
            audit(
                session,
                action="catalogue_illustration.cohort_published",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_media_cohort_publication",
                resource_id=publication.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"scope_kind": scope_kind, "scope_key": scope_key},
            )
        return await _cohort_response(session, scope_kind, scope_key)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc


@router.post("/cohorts/{scope_kind}/{scope_key}/unpublish", response_model=CohortResponse)
async def unpublish(
    scope_kind: Literal["manufacturer", "series", "presentation_group"],
    scope_key: str,
    payload: CohortUnpublishRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> CohortResponse:
    try:
        async with session.begin():
            publication = await unpublish_cohort(
                session,
                scope_kind=scope_kind,
                scope_key=scope_key,
                revoker_user_id=auth.user.id,
                reason=payload.reason,
            )
            audit(
                session,
                action="catalogue_illustration.cohort_unpublished",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_media_cohort_publication",
                resource_id=publication.id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"scope_kind": scope_kind, "scope_key": scope_key},
            )
        return await _cohort_response(session, scope_kind, scope_key)
    except CatalogueIllustrationReviewError as exc:
        raise _error(exc) from exc
