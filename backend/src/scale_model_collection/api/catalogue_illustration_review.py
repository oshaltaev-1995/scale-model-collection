"""Item-centric Catalogue illustration review API."""

from __future__ import annotations

import asyncio
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Integer, case, func, or_, select, text, true
from sqlalchemy.orm import aliased
from sqlalchemy.sql import cast as sql_cast
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_media_audit import relational_public_current
from scale_model_collection.api.catalogue_review_auth import ReviewerAuth
from scale_model_collection.api.owner_admin_auth import OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_context_name_expression,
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
    item_publication_readiness_many,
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
    public_manufacturer_group_keys,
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
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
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
    editorial_state: Literal["draft", "published", "archived", "deleted"]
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
    image_state: Literal[
        "no_image",
        "processing",
        "needs_review",
        "ready",
        "published",
        "replacement",
        "failed",
    ]
    owner_action_required: bool
    candidate_media_id: UUID | None
    candidate_status: str | None
    candidate_thumbnail_url: str | None
    candidate_source: Literal["manual_upload", "factory", "migration"] | None
    candidate_count: int
    publication_ready: bool
    publication_blockers: list[str]
    publication_state: Literal[
        "unpublished",
        "legacy_cohort",
        "active",
        "replacement_staged",
        "update_required",
        "revoked",
    ]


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


class BatchPreviewRequest(StrictRequest):
    item_ids: list[UUID] = Field(min_length=1, max_length=20)

    @field_validator("item_ids")
    @classmethod
    def unique_items(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate item")
        return value


class BatchPreviewItem(BaseModel):
    item_id: UUID
    name: str
    manufacturer_name: str
    ready: bool
    blockers: list[str]
    readiness_fingerprint: str
    selected_media_id: UUID | None
    published_media_id: UUID | None
    publication_state: Literal[
        "unpublished",
        "legacy_cohort",
        "active",
        "replacement_staged",
        "update_required",
        "revoked",
    ]
    public_projection_available: bool
    effect: Literal["new", "replacement", "unchanged", "withheld"]


class BatchPreviewResponse(BaseModel):
    total: int
    ready: int
    blocked: int
    replacements: int
    unchanged: int
    items: list[BatchPreviewItem]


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
        decision=cast(Literal["suitable", "replacement_required"], row.decision),
        comment=row.comment,
        decision_source=row.decision_source,
        reviewer_user_id=row.reviewer_user_id,
        source_ref=row.source_ref,
        selection_fingerprint=row.selection_fingerprint.hex(),
    )


def _publication_state(
    readiness: Any,
    *,
    public_projection_available: bool,
) -> Literal[
    "unpublished",
    "legacy_cohort",
    "active",
    "replacement_staged",
    "update_required",
    "revoked",
]:
    latest = readiness.latest_publication
    if latest is None:
        return "legacy_cohort" if public_projection_available else "unpublished"
    if latest.event_type == "revoked":
        return "revoked"
    if not public_projection_available:
        return "update_required"
    if latest.readiness_fingerprint == readiness.fingerprint:
        return "active"
    return "replacement_staged"


async def _item_responses(
    request: Request,
    session: DBSession,
    rows: list[tuple[Any, ...]],
    *,
    locale: str,
) -> list[IllustrationItemResponse]:
    ids = [row[0].id for row in rows]
    exact_replacements = {row[3] for row in rows if len(row) == 4 and row[3] is not None}
    selections = await current_selections(session, ids)
    decisions = await active_decisions(session, ids)
    item_publications = await latest_item_publications(session, ids)
    public_rows = await approved_primary_rows(session, ids, derivative_kind="thumbnail")
    readiness_by_item = await item_publication_readiness_many(session, ids)
    latest_media_rows = (
        await session.scalars(
            select(CatalogueMedia)
            .where(CatalogueMedia.catalogue_item_id.in_(ids))
            .distinct(CatalogueMedia.catalogue_item_id)
            .order_by(
                CatalogueMedia.catalogue_item_id,
                CatalogueMedia.id.in_(exact_replacements).desc(),
                CatalogueMedia.created_at.desc(),
                CatalogueMedia.id.desc(),
            )
        )
    ).all()
    latest_media = {row.catalogue_item_id: row for row in latest_media_rows}
    candidate_counts = {
        item_id: count
        for item_id, count in (
            await session.execute(
                select(CatalogueMedia.catalogue_item_id, func.count(CatalogueMedia.id))
                .where(CatalogueMedia.catalogue_item_id.in_(ids))
                .group_by(CatalogueMedia.catalogue_item_id)
            )
        ).all()
    }
    active_selection_sources = {
        item_id: source
        for item_id, source in (
            await session.execute(
                select(
                    CatalogueItemMediaSelection.catalogue_item_id,
                    CatalogueItemMediaSelection.source,
                ).where(
                    CatalogueItemMediaSelection.catalogue_item_id.in_(ids),
                    CatalogueItemMediaSelection.superseded_at.is_(None),
                )
            )
        ).all()
    }
    latest_ids = [row.id for row in latest_media_rows]
    factory_media_ids = set(
        await session.scalars(
            select(CatalogueIllustrationAttempt.catalogue_media_id).where(
                CatalogueIllustrationAttempt.catalogue_media_id.in_(latest_ids)
            )
        )
    )

    media_ids = {
        selection.media.duplicate_of_id or selection.media.id for selection in selections.values()
    }
    media_ids.update(row.duplicate_of_id or row.id for row in latest_media_rows)
    media_ids.update(media.id for media, _derivative in public_rows.values())
    derivative_rows = (
        await session.execute(
            select(
                CatalogueMediaDerivative.catalogue_media_id,
                CatalogueMediaDerivative.kind,
                CatalogueMediaDerivative.storage_key,
            ).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(media_ids),
                CatalogueMediaDerivative.kind.in_(("thumbnail", "detail")),
            )
        )
    ).all()
    storage = request.app.state.storage
    settings = request.app.state.settings
    try:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=storage_key,
                    expires_seconds=settings.s3_read_grant_seconds,
                )
                for _media_id, _kind, storage_key in derivative_rows
            )
        )
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    derivative_urls: dict[UUID, dict[str, str]] = {}
    for (media_id, kind, _storage_key), grant in zip(derivative_rows, grants, strict=True):
        derivative_urls.setdefault(media_id, {})[kind] = grant.url
    group_by_item = {
        item_id: key
        for key, group in CATALOGUE_PRESENTATION_GROUPS.items()
        for item_id in group.item_ids
    }
    responses: list[IllustrationItemResponse] = []
    for item, manufacturer_name, series_name, *_ in rows:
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
            urls = derivative_urls.get(canonical_media_id, {})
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
        latest_candidate = latest_media.get(item.id)
        candidate = latest_candidate or (selection.media if selection is not None else None)
        candidate_thumbnail_url = None
        candidate_source: Literal["manual_upload", "factory", "migration"] | None = None
        if candidate is not None:
            candidate_thumbnail_url = derivative_urls.get(
                candidate.duplicate_of_id or candidate.id, {}
            ).get("thumbnail")
            if candidate.id in factory_media_ids or (
                selection is not None
                and candidate.id == selection.media.id
                and selection.attempt_id is not None
            ):
                candidate_source = "factory"
            elif selection is not None and candidate.id == selection.media.id:
                candidate_source = cast(
                    Literal["manual_upload", "factory", "migration"] | None,
                    active_selection_sources.get(item.id) or "migration",
                )
            elif candidate.submitter_user_id is not None:
                candidate_source = "manual_upload"

        readiness = readiness_by_item[item.id]
        publication_state = _publication_state(
            readiness,
            public_projection_available=public,
        )
        public_media = public_rows.get(item.id)
        public_media_id = public_media[0].id if public_media is not None else None
        candidate_is_replacement = bool(
            public_media_id is not None
            and candidate is not None
            and (candidate.duplicate_of_id or candidate.id) != public_media_id
        )
        candidate_status = candidate.processing_status if candidate is not None else None
        if candidate_status in {"awaiting_upload", "quarantined", "processing"}:
            image_state = "processing"
        elif public and candidate_is_replacement:
            image_state = "replacement"
        elif public:
            image_state = "published"
        elif readiness.ready:
            image_state = "ready"
        elif review_state == "replacement_required":
            image_state = "replacement"
        elif candidate_status in {"failed", "rejected", "duplicate"}:
            image_state = "failed"
        elif selection is not None or candidate is not None:
            image_state = "needs_review"
        else:
            image_state = "no_image"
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
                review_state=cast(
                    Literal["no_image", "requires_review", "suitable", "replacement_required"],
                    review_state,
                ),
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
                image_state=cast(
                    Literal[
                        "no_image",
                        "processing",
                        "needs_review",
                        "ready",
                        "published",
                        "replacement",
                        "failed",
                    ],
                    image_state,
                ),
                owner_action_required=image_state not in {"processing", "published"},
                candidate_media_id=candidate.id if candidate is not None else None,
                candidate_status=candidate_status,
                candidate_thumbnail_url=candidate_thumbnail_url,
                candidate_source=candidate_source,
                candidate_count=candidate_counts.get(item.id, 0),
                publication_ready=readiness.ready,
                publication_blockers=list(readiness.blockers),
                publication_state=publication_state,
            )
        )
    return responses


def _natural_text_order(value: Any) -> tuple[Any, ...]:
    cleaned = func.btrim(value)
    first_number = func.substring(cleaned, r"([0-9]+)")
    return (
        case((value.is_(None), 1), else_=0),
        case((cleaned.op("~")(r"^[0-9]+$"), 0), else_=1),
        func.lower(func.regexp_replace(cleaned, r"[0-9].*$", "")),
        sql_cast(func.nullif(first_number, ""), Integer).nulls_last(),
        func.lower(cleaned),
    )


def _selection_exists() -> ColumnElement[bool]:
    persisted = (
        select(CatalogueItemMediaSelection.id)
        .where(
            CatalogueItemMediaSelection.catalogue_item_id == CatalogueItem.id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
        .exists()
    )
    factory = (
        select(CatalogueIllustrationAttempt.id)
        .join(
            CatalogueIllustrationJob,
            CatalogueIllustrationJob.id == CatalogueIllustrationAttempt.illustration_job_id,
        )
        .join(
            CatalogueIllustrationItemPlan,
            CatalogueIllustrationItemPlan.illustration_job_id == CatalogueIllustrationJob.id,
        )
        .join(CatalogueMedia, CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id)
        .where(
            CatalogueIllustrationItemPlan.catalogue_item_id == CatalogueItem.id,
            CatalogueIllustrationAttempt.attempt_number
            == CatalogueIllustrationJob.selected_attempt_number,
            CatalogueIllustrationJob.status == "published",
            CatalogueMedia.content_sha256.is_not(None),
        )
        .exists()
    )
    primary = (
        select(CatalogueMedia.id)
        .where(
            CatalogueMedia.catalogue_item_id == CatalogueItem.id,
            CatalogueMedia.processing_status == "approved",
            CatalogueMedia.is_primary.is_(True),
            CatalogueMedia.content_sha256.is_not(None),
        )
        .exists()
    )
    return or_(persisted, factory, primary)


def _decision_exists(decision: str | None = None) -> ColumnElement[bool]:
    predicates: list[ColumnElement[bool]] = [
        CatalogueItemMediaDecision.catalogue_item_id == CatalogueItem.id,
        CatalogueItemMediaDecision.superseded_at.is_(None),
    ]
    if decision is not None:
        predicates.append(CatalogueItemMediaDecision.decision == decision)
    return select(CatalogueItemMediaDecision.id).where(*predicates).exists()


def _latest_media_id() -> Any:
    return (
        select(CatalogueMedia.id)
        .where(CatalogueMedia.catalogue_item_id == CatalogueItem.id)
        .order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
        .limit(1)
        .correlate(CatalogueItem)
        .scalar_subquery()
    )


def _item_publication_exists() -> ColumnElement[bool]:
    return (
        select(CatalogueMediaItemPublication.id)
        .where(CatalogueMediaItemPublication.catalogue_item_id == CatalogueItem.id)
        .exists()
    )


def _latest_item_publication_id() -> Any:
    return (
        select(CatalogueMediaItemPublication.id)
        .where(CatalogueMediaItemPublication.catalogue_item_id == CatalogueItem.id)
        .order_by(CatalogueMediaItemPublication.event_number.desc())
        .limit(1)
        .correlate(CatalogueItem)
        .scalar_subquery()
    )


def _public_basis_exists() -> ColumnElement[bool]:
    current_item = (
        select(CatalogueMediaItemPublication.id)
        .where(
            CatalogueMediaItemPublication.id == _latest_item_publication_id(),
            CatalogueMediaItemPublication.event_type == "published",
        )
        .exists()
    )
    legacy = (
        select(CatalogueMediaCohortPublicationItem.publication_id)
        .join(
            CatalogueMediaCohortPublication,
            CatalogueMediaCohortPublication.id
            == CatalogueMediaCohortPublicationItem.publication_id,
        )
        .where(
            CatalogueMediaCohortPublicationItem.catalogue_item_id == CatalogueItem.id,
            CatalogueMediaCohortPublication.revoked_at.is_(None),
            CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
            ~_item_publication_exists(),
        )
        .exists()
    )
    return or_(current_item, legacy)


def _candidate_source_predicate(source: str, work_replacement: Any = None) -> ColumnElement[bool]:
    candidate_id = _latest_media_id()
    context: tuple[Any, ...] = (CatalogueItem,)
    if work_replacement is not None:
        candidate_id = func.coalesce(work_replacement.c.id, candidate_id)
        context += (work_replacement,)
    persisted_for_latest = (
        select(CatalogueItemMediaSelection.id)
        .where(
            CatalogueItemMediaSelection.catalogue_item_id == CatalogueItem.id,
            CatalogueItemMediaSelection.catalogue_media_id == candidate_id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
            CatalogueItemMediaSelection.source == source,
        )
        .correlate(*context)
        .exists()
    )
    if source == "factory":
        factory_latest = (
            select(CatalogueIllustrationAttempt.id)
            .where(CatalogueIllustrationAttempt.catalogue_media_id == candidate_id)
            .correlate(*context)
            .exists()
        )
        return or_(persisted_for_latest, factory_latest)
    if source == "manual_upload":
        historical_latest = (
            select(CatalogueItemMediaSelection.id)
            .where(
                CatalogueItemMediaSelection.catalogue_item_id == CatalogueItem.id,
                CatalogueItemMediaSelection.catalogue_media_id == candidate_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
                CatalogueItemMediaSelection.source == "migration",
            )
            .correlate(*context)
            .exists()
        )
        manual_latest = (
            select(CatalogueMedia.id)
            .where(
                CatalogueMedia.id == candidate_id,
                CatalogueMedia.submitter_user_id.is_not(None),
                ~historical_latest,
                ~select(CatalogueIllustrationAttempt.id)
                .where(CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id)
                .exists(),
            )
            .correlate(*context)
            .exists()
        )
        return or_(persisted_for_latest, manual_latest)
    return persisted_for_latest


def _review_state_predicate(state: str) -> ColumnElement[bool]:
    selection = _selection_exists()
    suitable = _decision_exists("suitable")
    replacement = _decision_exists("replacement_required")
    if state == "no_image":
        return ~selection
    if state == "suitable":
        return suitable
    if state == "replacement_required":
        return replacement
    return selection & ~suitable & ~replacement


def _queue_state_predicate(
    state: str, *, work_public: Any = None, work_replacement: Any = None
) -> ColumnElement[bool]:
    selection = _selection_exists()
    public = work_public.c.id.is_not(None) if work_public is not None else _public_basis_exists()
    candidate_id = _latest_media_id()
    context: tuple[Any, ...] = (CatalogueItem,)
    if work_replacement is not None:
        candidate_id = func.coalesce(work_replacement.c.id, candidate_id)
        context += (work_replacement,)

    def candidate_status(*states: str) -> ColumnElement[bool]:
        return (
            select(CatalogueMedia.id)
            .where(
                CatalogueMedia.id == candidate_id,
                CatalogueMedia.processing_status.in_(states),
            )
            .correlate(*context)
            .exists()
        )

    processing = candidate_status("awaiting_upload", "quarantined", "processing")
    failed = candidate_status("failed", "rejected", "duplicate")
    pending_review = candidate_status("pending_review")
    suitable = _decision_exists("suitable")
    replacement = _decision_exists("replacement_required")
    if state == "no_image":
        return (
            ~selection
            & ~select(CatalogueMedia.id)
            .where(CatalogueMedia.catalogue_item_id == CatalogueItem.id)
            .exists()
        )
    if state == "processing":
        return processing
    if state == "needs_review":
        return pending_review | failed | (selection & ~suitable & ~replacement)
    if state == "ready":
        return suitable & ~public
    if state == "published":
        return public
    if work_replacement is not None:
        return or_(replacement, work_replacement.c.id.is_not(None))
    return replacement | (public & (pending_review | processing | failed))


def _queue_work_sources() -> tuple[Any, Any]:
    """Find the valid public file and any independently unfinished candidate per model."""

    public = (
        select(
            CatalogueMedia.id,
            CatalogueMedia.created_at,
            func.coalesce(CatalogueMedia.duplicate_of_id, CatalogueMedia.id).label("canonical_id"),
        )
        .where(
            CatalogueMedia.catalogue_item_id == CatalogueItem.id,
            relational_public_current(),
        )
        .correlate(CatalogueItem, CatalogueManufacturer, CatalogueSeries)
        .limit(1)
        .lateral("queue_public")
    )
    candidate = aliased(CatalogueMedia)
    selected = (
        select(CatalogueItemMediaSelection.id)
        .where(
            CatalogueItemMediaSelection.catalogue_item_id == CatalogueItem.id,
            CatalogueItemMediaSelection.catalogue_media_id == candidate.id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
        .correlate(CatalogueItem, candidate)
        .exists()
    )
    replacement = (
        select(candidate.id)
        .where(
            public.c.id.is_not(None),
            candidate.catalogue_item_id == CatalogueItem.id,
            func.coalesce(candidate.duplicate_of_id, candidate.id) != public.c.canonical_id,
            candidate.processing_status.in_(
                ("awaiting_upload", "quarantined", "processing", "pending_review", "approved")
            ),
            or_(candidate.created_at > public.c.created_at, selected),
        )
        .order_by(candidate.created_at.desc(), candidate.id.desc())
        .correlate(CatalogueItem, public)
        .limit(1)
        .lateral("queue_replacement")
    )
    return public, replacement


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
    queue_state: Literal[
        "no_image", "processing", "needs_review", "ready", "published", "replacement"
    ]
    | None = None,
    candidate_source: Literal["manual_upload", "factory", "migration"] | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    open_work_only: bool = False,
) -> IllustrationItemPage:
    predicates: list[ColumnElement[bool]] = [CatalogueItem.merged_into_id.is_(None)]
    if manufacturer_id:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    resolved_group_manufacturer_id: UUID | None = None
    if manufacturer_group is not None:
        if manufacturer_group not in await public_manufacturer_group_keys(session):
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        predicates.append(await public_manufacturer_group_predicate(session, manufacturer_group))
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
    summary_predicates = list(predicates)
    locale = requested_locale(request, _auth.user.preferred_locale)
    base_from = (
        select(
            CatalogueItem,
            catalogue_context_name_expression(CatalogueManufacturer, locale),
            catalogue_context_name_expression(CatalogueSeries, locale),
        )
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
    )
    work_public = work_replacement = None
    if open_work_only:
        # The audit's exact public predicate contains nested immutable-evidence checks.
        await session.execute(text("SET LOCAL jit = off"))
        work_public, work_replacement = _queue_work_sources()
        base_from = (
            base_from.outerjoin(work_public, true())
            .outerjoin(work_replacement, true())
            .add_columns(work_replacement.c.id)
        )
        predicates.append(or_(work_public.c.id.is_(None), work_replacement.c.id.is_not(None)))
    if candidate_source is not None:
        summary_predicates.append(_candidate_source_predicate(candidate_source))
        predicates.append(_candidate_source_predicate(candidate_source, work_replacement))
    if review_state is not None:
        predicates.append(_review_state_predicate(review_state))
    if queue_state is not None:
        predicates.append(
            _queue_state_predicate(
                queue_state, work_public=work_public, work_replacement=work_replacement
            )
        )
    total = int(
        await session.scalar(
            select(func.count()).select_from(base_from.where(*predicates).subquery())
        )
        or 0
    )
    summary_row = (
        await session.execute(
            select(
                func.count(CatalogueItem.id),
                func.count(CatalogueItem.id).filter(_review_state_predicate("suitable")),
                func.count(CatalogueItem.id).filter(_review_state_predicate("requires_review")),
                func.count(CatalogueItem.id).filter(
                    _review_state_predicate("replacement_required")
                ),
                func.count(CatalogueItem.id).filter(_review_state_predicate("no_image")),
                func.count(CatalogueItem.id).filter(_public_basis_exists()),
            )
            .select_from(CatalogueItem)
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(*summary_predicates)
        )
    ).one()

    if presentation_group is not None:
        ordinal = CATALOGUE_PRESENTATION_GROUPS[presentation_group].ordinal_by_item_id
        order_by: tuple[Any, ...] = (
            case(ordinal, value=CatalogueItem.id, else_=len(ordinal) + 1),
            CatalogueItem.id,
        )
    else:
        order_by = (
            CatalogueManufacturer.normalized_name,
            case((CatalogueSeries.normalized_name.is_(None), 1), else_=0),
            CatalogueSeries.normalized_name,
            *_natural_text_order(CatalogueItem.issue_number),
            *_natural_text_order(CatalogueItem.article_number),
            catalogue_item_sort_expression(locale),
            CatalogueItem.id,
        )

    rows = (
        await session.execute(
            base_from.where(*predicates)
            .order_by(*order_by)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    row_tuples = [tuple(row) for row in rows]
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
        item_count=int(summary_row[0]),
        suitable_count=int(summary_row[1]),
        requires_review_count=int(summary_row[2]),
        replacement_required_count=int(summary_row[3]),
        no_image_count=int(summary_row[4]),
        published_count=int(summary_row[5]),
    )
    projected = await _item_responses(
        request,
        session,
        row_tuples,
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


@router.post("/items/batch-preview", response_model=BatchPreviewResponse)
async def batch_preview(
    payload: BatchPreviewRequest,
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
) -> BatchPreviewResponse:
    """Return an exact, non-mutating preview for a bounded selection of Catalogue items."""

    readiness_by_item = await item_publication_readiness_many(session, payload.item_ids)
    if len(readiness_by_item) != len(payload.item_ids):
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    public_rows = await approved_primary_rows(
        session, payload.item_ids, derivative_kind="thumbnail"
    )
    locale = requested_locale(request, auth.user.preferred_locale)
    item_rows = (
        await session.execute(
            select(
                CatalogueItem,
                catalogue_context_name_expression(CatalogueManufacturer, locale),
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .where(CatalogueItem.id.in_(payload.item_ids))
        )
    ).all()
    names = {
        item.id: (catalogue_item_display_name(item, locale), manufacturer_name)
        for item, manufacturer_name in item_rows
    }
    items: list[BatchPreviewItem] = []
    for item_id in payload.item_ids:
        readiness = readiness_by_item[item_id]
        public = item_id in public_rows
        publication_state = _publication_state(
            readiness,
            public_projection_available=public,
        )
        published_media_id = public_rows[item_id][0].id if public else None
        selected_media_id = readiness.selection.media.id if readiness.selection else None
        selected_projection_media_id = (
            readiness.selection.media.duplicate_of_id or readiness.selection.media.id
            if readiness.selection
            else None
        )
        if readiness.ready:
            if not public:
                effect: Literal["new", "replacement", "unchanged", "withheld"] = "new"
            elif published_media_id == selected_projection_media_id:
                effect = "unchanged"
            else:
                effect = "replacement"
        else:
            effect = "unchanged" if public else "withheld"
        name, manufacturer_name = names[item_id]
        items.append(
            BatchPreviewItem(
                item_id=item_id,
                name=name,
                manufacturer_name=manufacturer_name,
                ready=readiness.ready,
                blockers=list(readiness.blockers),
                readiness_fingerprint=readiness.publication_fingerprint.hex(),
                selected_media_id=selected_media_id,
                published_media_id=published_media_id,
                publication_state=publication_state,
                public_projection_available=public,
                effect=effect,
            )
        )
    return BatchPreviewResponse(
        total=len(items),
        ready=sum(item.ready for item in items),
        blocked=sum(not item.ready for item in items),
        replacements=sum(item.effect == "replacement" for item in items),
        unchanged=sum(item.effect == "unchanged" for item in items),
        items=items,
    )


@router.get("/items/{item_id}", response_model=IllustrationItemDetail)
async def item_detail(
    item_id: UUID, request: Request, _auth: ReviewerAuth, session: DBSession
) -> IllustrationItemDetail:
    locale = requested_locale(request, _auth.user.preferred_locale)
    row = (
        await session.execute(
            select(
                CatalogueItem,
                catalogue_context_name_expression(CatalogueManufacturer, locale),
                catalogue_context_name_expression(CatalogueSeries, locale),
            )
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(CatalogueItem.id == item_id, CatalogueItem.merged_into_id.is_(None))
        )
    ).one_or_none()
    if row is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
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
        scope_kind=cast(Literal["manufacturer", "series", "presentation_group"], scope_kind),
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
