"""Bounded Owner/Reviewer-wide CatalogueMedia audit projections."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    Integer,
    String,
    and_,
    case,
    exists,
    func,
    literal,
    or_,
    select,
    text,
    union_all,
)
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import aliased
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_context_name_expression,
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    approved_primary_rows,
)
from scale_model_collection.catalogue_media_review import (
    ITEM_PUBLICATION_POLICY_VERSION,
)
from scale_model_collection.catalogue_search import (
    catalogue_search_predicate,
    normalize_catalogue_search_text,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIllustrationAttempt,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueMerge,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSeries,
    PublicProfile,
)

router = APIRouter(
    prefix="/api/v1/catalogue/review/media/audit",
    tags=["catalogue-media-audit"],
)

AuditView = Literal["images", "attention"]
TechnicalState = Literal[
    "awaiting_upload",
    "quarantined",
    "processing",
    "pending_review",
    "approved",
    "rejected",
    "withdrawn",
    "hidden",
    "duplicate",
    "failed",
]
RightsState = Literal["complete", "incomplete"]
SelectionState = Literal["active", "historical", "unselected"]
SuitabilityState = Literal["suitable", "replacement_required", "stale", "none"]
PublicationState = Literal["current", "historical", "stale", "revoked", "never"]
Lineage = Literal["manual_upload", "factory", "migration", "unknown"]
OrchestrationState = Literal[
    "quick_publish_pending",
    "quick_publish_failed",
    "batch_pending",
    "batch_failed",
    "none",
]
AttentionReason = Literal[
    "processing_failed",
    "rights_incomplete",
    "review_needed",
    "missing_active_selection",
    "stale_suitability",
    "rejected_replacement",
    "stale_publication",
    "quick_publish_pending",
    "quick_publish_failed",
    "batch_pending",
    "batch_failed",
]

_ATTENTION_REASONS: tuple[AttentionReason, ...] = (
    "processing_failed",
    "rights_incomplete",
    "review_needed",
    "missing_active_selection",
    "stale_suitability",
    "rejected_replacement",
    "stale_publication",
    "quick_publish_pending",
    "quick_publish_failed",
    "batch_pending",
    "batch_failed",
)
_ATTENTION_RANK = {reason: index for index, reason in enumerate(_ATTENTION_REASONS)}
_HISTORY_RANKS = frozenset({30, 31, 32, 33, 34, 40, 41, 42, 51, 53})
_HISTORY_TYPES = frozenset(
    {
        "media.submitted",
        "media.approved",
        "media.rejected",
        "media.hidden",
        "media.unhidden",
        "media.withdrawn",
        "media.selected",
        "media.suitability_recorded",
        "publication.item_published",
        "publication.item_revoked",
        "publication.cohort_published",
        "publication.cohort_revoked",
        "automation.quick_step",
        "automation.batch_result",
    }
)


class MediaAuditModelContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    manufacturer_id: UUID
    manufacturer_name: str
    series_id: UUID | None
    series_name: str | None
    editorial_state: str
    is_tombstone: bool
    survivor_item_id: UUID | None = None


class MediaAuditOriginalContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    is_tombstone: bool
    survivor_item_id: UUID | None = None


class MediaAuditPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["available", "missing"]
    url: str | None = None


class MediaAuditRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selection_state: SelectionState
    selection_id: UUID | None = None
    suitability_state: SuitabilityState
    decision_id: UUID | None = None
    publication_state: PublicationState
    publication_id: UUID | None = None
    currently_public: bool
    quick_publish_state: str | None = None
    batch_state: str | None = None
    batch_result: str | None = None


class MediaAuditItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_id: UUID
    current_item: MediaAuditModelContext
    original_item: MediaAuditOriginalContext
    moved_after_merge: bool
    created_at: datetime
    updated_at: datetime
    technical_state: TechnicalState
    error_code: str | None
    content_kind: str
    media_type: str | None
    width: int | None
    height: int | None
    duplicate_of_id: UUID | None
    lineage: Lineage
    rights_state: RightsState
    relationship: MediaAuditRelationship
    attention_reasons: list[AttentionReason]
    preview: MediaAuditPreview


class MediaAuditPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    view: AuditView
    items: list[MediaAuditItem]
    next_cursor: str | None
    returned_count: int


class MediaAuditHistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    event_type: str
    occurred_at: datetime
    catalogue_item: MediaAuditModelContext
    media_id: UUID | None
    source_kind: str
    source_id: str
    outcome: str | None
    actor_label: str | None
    actor_relationship: Literal["performed_by", "authorized_by"]
    legacy_review_basis: Literal["legacy_current_state", "legacy_unmoved_audit"] | None
    preview: MediaAuditPreview | None = None


class MediaAuditHistoryPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[MediaAuditHistoryItem]
    next_cursor: str | None
    returned_count: int


def _encoded_cursor(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decoded_payload(value: str) -> dict[str, object]:
    try:
        padding = "=" * (-len(value) % 4)
        decoded = base64.urlsafe_b64decode(value + padding)
        payload = json.loads(decoded)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422) from exc
    if not isinstance(payload, dict) or type(payload.get("v")) is not int or payload["v"] != 1:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    return payload


def _aware_timestamp(value: object) -> datetime:
    if type(value) is not str or not value or len(value) > 64:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(UTC)
    except (OverflowError, ValueError) as exc:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422) from exc


def _utc_query_timestamp(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    try:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError
        return value.astimezone(UTC)
    except (OverflowError, ValueError) as exc:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_DATE_INVALID", 422) from exc


def _cursor_uuid(value: object) -> UUID:
    if type(value) is not str or len(value) > 36:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    try:
        return UUID(value)
    except ValueError as exc:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422) from exc


def _filter_digest(kind: str, values: dict[str, object]) -> str:
    encoded = json.dumps(
        {"kind": kind, **values},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _decode_audit_cursor(
    value: str, *, view: AuditView, filter_digest: str
) -> tuple[int | None, datetime, UUID]:
    payload = _decoded_payload(value)
    if payload.get("kind") != view or payload.get("filter") != filter_digest:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    rank: int | None = None
    if view == "attention":
        candidate = payload.get("rank")
        if type(candidate) is not int or candidate not in _ATTENTION_RANK.values():
            raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
        rank = candidate
    elif "rank" in payload:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    return rank, _aware_timestamp(payload.get("created_at")), _cursor_uuid(payload.get("id"))


def _decode_history_cursor(value: str, *, filter_digest: str) -> tuple[datetime, int, str]:
    payload = _decoded_payload(value)
    if payload.get("kind") != "history" or payload.get("filter") != filter_digest:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    rank = payload.get("rank")
    event_id = payload.get("event_id")
    if type(rank) is not int or rank not in _HISTORY_RANKS:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    if type(event_id) is not str or not event_id or len(event_id) > 200:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
    return _aware_timestamp(payload.get("occurred_at")), rank, event_id


def _validate_dates(date_from: datetime | None, date_to: datetime | None) -> None:
    normalized_from = _utc_query_timestamp(date_from)
    normalized_to = _utc_query_timestamp(date_to)
    if (
        normalized_from is not None
        and normalized_to is not None
        and normalized_from > normalized_to
    ):
        raise auth_error("CATALOGUE_MEDIA_AUDIT_DATE_INVALID", 422)


def _rights_complete(media: Any = CatalogueMedia) -> ColumnElement[bool]:
    common = and_(
        media.rights_confirmed.is_(True),
        media.rights_basis.is_not(None),
        media.rights_declaration_version.is_not(None),
        media.rights_declared_at.is_not(None),
        or_(media.attribution_required.is_(False), media.public_attribution.is_not(None)),
    )
    basis = or_(
        media.rights_basis == "own_work",
        and_(
            media.rights_basis == "licensed",
            media.source_url.is_not(None),
            media.licence_name.is_not(None),
            media.licence_url.is_not(None),
        ),
        and_(
            media.rights_basis == "rights_holder_permission",
            media.permission_reference.is_not(None),
        ),
        and_(
            media.rights_basis == "public_domain",
            media.source_url.is_not(None),
            media.evidence_note.is_not(None),
        ),
        and_(media.rights_basis == "generated", media.evidence_note.is_not(None)),
    )
    return and_(common, basis)


def _rights_complete_value(media: CatalogueMedia) -> bool:
    common = bool(
        media.rights_confirmed
        and media.rights_basis
        and media.rights_declaration_version
        and media.rights_declared_at
        and (not media.attribution_required or media.public_attribution)
    )
    if not common:
        return False
    if media.rights_basis == "own_work":
        return True
    if media.rights_basis == "licensed":
        return bool(media.source_url and media.licence_name and media.licence_url)
    if media.rights_basis == "rights_holder_permission":
        return bool(media.permission_reference)
    if media.rights_basis == "public_domain":
        return bool(media.source_url and media.evidence_note)
    if media.rights_basis == "generated":
        return bool(media.evidence_note)
    return False


def _json_scalar(value: Any) -> Any:
    """Render one PostgreSQL value with Python canonical-JSON scalar semantics."""

    return func.coalesce(sql_cast(func.to_jsonb(value), String), literal("null"))


def _sha256_payload(*parts: Any) -> Any:
    return func.sha256(func.convert_to(func.concat(*parts), literal("UTF8")))


def _python_ascii_json(payload: Any) -> Any:
    """Render JSON text like ``json.dumps(..., ensure_ascii=True)``.

    PostgreSQL's JSON scalar renderer keeps Unicode code points while the two historical
    publication fingerprints intentionally use Python's default ASCII escaping.  Escaping the
    already-valid compact JSON text preserves its quote/control escapes and converts DEL plus
    non-ASCII code points (including supplementary-plane surrogate pairs).
    """

    characters = (
        func.regexp_split_to_table(payload, literal(""))
        .table_valued("character", with_ordinality="ordinal")
        .render_derived()
    )
    codepoint = func.ascii(characters.c.character)
    supplementary = codepoint - 0x10000
    high_surrogate = 0xD800 + sql_cast(func.floor(supplementary / 0x400), Integer)
    low_surrogate = 0xDC00 + func.mod(supplementary, 0x400)
    escaped = case(
        (codepoint < 0x7F, characters.c.character),
        (
            codepoint <= 0xFFFF,
            func.concat(
                literal("\\u"),
                func.lpad(func.to_hex(codepoint), 4, literal("0")),
            ),
        ),
        else_=func.concat(
            literal("\\u"),
            func.lpad(func.to_hex(high_surrogate), 4, literal("0")),
            literal("\\u"),
            func.lpad(func.to_hex(low_surrogate), 4, literal("0")),
        ),
    )
    escaped_payload = (
        select(
            func.string_agg(
                escaped,
                aggregate_order_by(literal(""), characters.c.ordinal),
            )
        )
        .select_from(characters)
        .scalar_subquery()
    )
    return case(
        (
            and_(
                func.char_length(payload) == func.octet_length(payload),
                func.strpos(payload, func.chr(0x7F)) == 0,
            ),
            payload,
        ),
        else_=escaped_payload,
    )


def _item_facts_fingerprint_expression(item: Any = CatalogueItem) -> Any:
    """Match catalogue_media_review.item_facts_fingerprint inside bounded SQL reads."""

    payload = func.concat(
        literal('{"article_number":'),
        _json_scalar(item.article_number),
        literal(',"brand_id":'),
        _json_scalar(sql_cast(item.brand_id, String)),
        literal(',"colour_name":'),
        _json_scalar(item.colour_name),
        literal(',"display_name_en":'),
        _json_scalar(item.display_name_en),
        literal(',"display_name_ru":'),
        _json_scalar(item.display_name_ru),
        literal(',"issue_number":'),
        _json_scalar(item.issue_number),
        literal(',"manufacturer_id":'),
        _json_scalar(sql_cast(item.manufacturer_id, String)),
        literal(',"name":'),
        _json_scalar(item.name),
        literal(',"prototype_model":'),
        _json_scalar(item.prototype_model),
        literal(',"release_date":'),
        _json_scalar(item.release_date),
        literal(',"scale_id":'),
        _json_scalar(sql_cast(item.scale_id, String)),
        literal(',"series_id":'),
        _json_scalar(sql_cast(item.series_id, String)),
        literal("}"),
    )
    return _sha256_payload(_python_ascii_json(payload))


def _media_review_fingerprint_expression(media: Any = CatalogueMedia) -> Any:
    """Match catalogue_media.review_fingerprint without exposing declaration evidence."""

    declaration = func.concat(
        literal('{"attribution_required":'),
        _json_scalar(media.attribution_required),
        literal(',"caption":'),
        _json_scalar(media.caption),
        literal(',"confirmed":'),
        _json_scalar(media.rights_confirmed),
        literal(',"evidence_note":'),
        _json_scalar(media.evidence_note),
        literal(',"licence_name":'),
        _json_scalar(media.licence_name),
        literal(',"licence_url":'),
        _json_scalar(media.licence_url),
        literal(',"permission_reference":'),
        _json_scalar(media.permission_reference),
        literal(',"public_attribution":'),
        _json_scalar(media.public_attribution),
        literal(',"rights_basis":'),
        _json_scalar(media.rights_basis),
        literal(',"source_url":'),
        _json_scalar(media.source_url),
        literal("}"),
    )
    return _sha256_payload(
        literal('{"byte_size":'),
        _json_scalar(media.byte_size),
        literal(',"catalogue_item_id":'),
        _json_scalar(sql_cast(media.catalogue_item_id, String)),
        literal(',"content_kind":'),
        _json_scalar(media.content_kind),
        literal(',"content_sha256":'),
        _json_scalar(func.encode(media.content_sha256, literal("hex"))),
        literal(',"declaration":'),
        declaration,
        literal(',"declaration_version":'),
        _json_scalar(media.rights_declaration_version),
        literal(',"declared_media_type":'),
        _json_scalar(media.declared_media_type),
        literal(',"detected_media_type":'),
        _json_scalar(media.detected_media_type),
        literal(',"height":'),
        _json_scalar(media.height),
        literal(',"id":'),
        _json_scalar(sql_cast(media.id, String)),
        literal(',"media_type":'),
        _json_scalar(media.media_type),
        literal(',"prototype_granularity":'),
        _json_scalar(media.prototype_granularity),
        literal(',"width":'),
        _json_scalar(media.width),
        literal("}"),
    )


def _derivative_manifest_fingerprint_expression(media_id: Any) -> Any:
    derivative = aliased(CatalogueMediaDerivative)
    entry = func.concat(
        literal('{"byte_size":'),
        _json_scalar(derivative.byte_size),
        literal(',"height":'),
        _json_scalar(derivative.height),
        literal(',"id":'),
        _json_scalar(sql_cast(derivative.id, String)),
        literal(',"kind":'),
        _json_scalar(derivative.kind),
        literal(',"media_type":'),
        _json_scalar(derivative.media_type),
        literal(',"storage_key":'),
        _json_scalar(derivative.storage_key),
        literal(',"width":'),
        _json_scalar(derivative.width),
        literal("}"),
    )
    manifest = (
        select(
            func.concat(
                literal("["),
                func.coalesce(
                    func.string_agg(
                        entry,
                        aggregate_order_by(literal(","), derivative.kind),
                    ),
                    literal(""),
                ),
                literal("]"),
            )
        )
        .where(derivative.catalogue_media_id == media_id)
        .correlate_except(derivative)
        .scalar_subquery()
    )
    return func.sha256(func.convert_to(_python_ascii_json(manifest), literal("UTF8")))


def _active_selection() -> ColumnElement[bool]:
    return exists(
        select(CatalogueItemMediaSelection.id).where(
            CatalogueItemMediaSelection.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
    )


def _item_has_active_selection() -> ColumnElement[bool]:
    return exists(
        select(CatalogueItemMediaSelection.id).where(
            CatalogueItemMediaSelection.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
    )


def _selection_history() -> ColumnElement[bool]:
    return exists(
        select(CatalogueItemMediaSelection.id).where(
            CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id
        )
    )


def _current_decision(decision: str | None = None) -> ColumnElement[bool]:
    predicates: list[ColumnElement[bool]] = [
        CatalogueItemMediaDecision.catalogue_item_id == CatalogueMedia.catalogue_item_id,
        CatalogueItemMediaDecision.catalogue_media_id == CatalogueMedia.id,
        CatalogueItemMediaDecision.superseded_at.is_(None),
        CatalogueItemMediaSelection.catalogue_item_id == CatalogueMedia.catalogue_item_id,
        CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id,
        CatalogueItemMediaSelection.superseded_at.is_(None),
        CatalogueItemMediaDecision.selection_fingerprint
        == CatalogueItemMediaSelection.selection_fingerprint,
        CatalogueItemMediaDecision.content_sha256 == CatalogueItemMediaSelection.content_sha256,
        CatalogueMedia.content_sha256 == CatalogueItemMediaSelection.content_sha256,
    ]
    if decision is not None:
        predicates.append(CatalogueItemMediaDecision.decision == decision)
    return exists(
        select(CatalogueItemMediaDecision.id)
        .join(
            CatalogueItemMediaSelection,
            CatalogueItemMediaSelection.catalogue_item_id
            == CatalogueItemMediaDecision.catalogue_item_id,
        )
        .where(*predicates)
    )


def _decision_history() -> ColumnElement[bool]:
    return exists(
        select(CatalogueItemMediaDecision.id).where(
            CatalogueItemMediaDecision.catalogue_media_id == CatalogueMedia.id
        )
    )


def _latest_media() -> ColumnElement[bool]:
    newer = aliased(CatalogueMedia)
    return ~exists(
        select(newer.id).where(
            newer.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            or_(
                newer.created_at > CatalogueMedia.created_at,
                and_(newer.created_at == CatalogueMedia.created_at, newer.id > CatalogueMedia.id),
            ),
        )
    )


def _latest_item_publication_number() -> Any:
    return (
        select(func.max(CatalogueMediaItemPublication.event_number))
        .where(CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )


def _latest_item_publication_for_media() -> ColumnElement[bool]:
    return exists(
        select(CatalogueMediaItemPublication.id).where(
            CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            CatalogueMediaItemPublication.event_number == _latest_item_publication_number(),
            CatalogueMediaItemPublication.event_type == "published",
            CatalogueMediaItemPublication.policy_version == ITEM_PUBLICATION_POLICY_VERSION,
            CatalogueMediaItemPublication.catalogue_media_id == CatalogueMedia.id,
        )
    )


def _valid_latest_item_publication_for_media() -> ColumnElement[bool]:
    publication = aliased(CatalogueMediaItemPublication)
    selection = aliased(CatalogueItemMediaSelection)
    decision = aliased(CatalogueItemMediaDecision)
    canonical_media = aliased(CatalogueMedia)
    canonical_id = func.coalesce(CatalogueMedia.duplicate_of_id, CatalogueMedia.id)
    return exists(
        select(publication.id)
        .join(selection, selection.id == publication.selection_id)
        .join(decision, decision.id == publication.decision_id)
        .join(canonical_media, canonical_media.id == canonical_id)
        .correlate(CatalogueMedia, CatalogueItem)
        .where(
            publication.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            publication.event_number == _latest_item_publication_number(),
            publication.event_type == "published",
            publication.policy_version == ITEM_PUBLICATION_POLICY_VERSION,
            publication.catalogue_media_id == CatalogueMedia.id,
            publication.content_sha256 == CatalogueMedia.content_sha256,
            publication.media_review_fingerprint == CatalogueMedia.review_fingerprint,
            CatalogueMedia.review_fingerprint == _media_review_fingerprint_expression(),
            publication.item_facts_fingerprint == _item_facts_fingerprint_expression(CatalogueItem),
            selection.catalogue_item_id == publication.catalogue_item_id,
            selection.catalogue_media_id == publication.catalogue_media_id,
            selection.selection_fingerprint == publication.selection_fingerprint,
            selection.content_sha256 == publication.content_sha256,
            decision.catalogue_item_id == publication.catalogue_item_id,
            decision.catalogue_media_id == publication.catalogue_media_id,
            decision.selection_fingerprint == publication.selection_fingerprint,
            decision.content_sha256 == publication.content_sha256,
            decision.decision == "suitable",
            or_(selection.superseded_at.is_not(None), decision.superseded_at.is_(None)),
            canonical_media.processing_status == "approved",
            _rights_complete(canonical_media),
            canonical_media.content_sha256 == publication.content_sha256,
            canonical_media.review_fingerprint
            == _media_review_fingerprint_expression(canonical_media),
            canonical_media.review_fingerprint == publication.canonical_review_fingerprint,
            publication.derivative_manifest_fingerprint
            == _derivative_manifest_fingerprint_expression(canonical_media.id),
            exists(
                select(CatalogueMediaDerivative.id).where(
                    CatalogueMediaDerivative.catalogue_media_id == canonical_media.id,
                    CatalogueMediaDerivative.kind == "thumbnail",
                )
            ),
        )
    )


def _item_has_valid_item_publication() -> ColumnElement[bool]:
    publication = aliased(CatalogueMediaItemPublication)
    selected_media = aliased(CatalogueMedia)
    canonical_media = aliased(CatalogueMedia)
    selection = aliased(CatalogueItemMediaSelection)
    decision = aliased(CatalogueItemMediaDecision)
    latest_number = (
        select(func.max(CatalogueMediaItemPublication.event_number))
        .where(CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    return exists(
        select(publication.id)
        .join(selected_media, selected_media.id == publication.catalogue_media_id)
        .join(
            canonical_media,
            canonical_media.id == func.coalesce(selected_media.duplicate_of_id, selected_media.id),
        )
        .join(selection, selection.id == publication.selection_id)
        .join(decision, decision.id == publication.decision_id)
        .where(
            publication.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            publication.event_number == latest_number,
            publication.event_type == "published",
            publication.policy_version == ITEM_PUBLICATION_POLICY_VERSION,
            publication.content_sha256 == selected_media.content_sha256,
            publication.media_review_fingerprint == selected_media.review_fingerprint,
            selected_media.review_fingerprint
            == _media_review_fingerprint_expression(selected_media),
            publication.item_facts_fingerprint == _item_facts_fingerprint_expression(CatalogueItem),
            selection.catalogue_item_id == publication.catalogue_item_id,
            selection.catalogue_media_id == publication.catalogue_media_id,
            selection.selection_fingerprint == publication.selection_fingerprint,
            selection.content_sha256 == publication.content_sha256,
            decision.catalogue_item_id == publication.catalogue_item_id,
            decision.catalogue_media_id == publication.catalogue_media_id,
            decision.selection_fingerprint == publication.selection_fingerprint,
            decision.content_sha256 == publication.content_sha256,
            decision.decision == "suitable",
            or_(selection.superseded_at.is_not(None), decision.superseded_at.is_(None)),
            canonical_media.processing_status == "approved",
            _rights_complete(canonical_media),
            canonical_media.content_sha256 == publication.content_sha256,
            canonical_media.review_fingerprint
            == _media_review_fingerprint_expression(canonical_media),
            canonical_media.review_fingerprint == publication.canonical_review_fingerprint,
            publication.derivative_manifest_fingerprint
            == _derivative_manifest_fingerprint_expression(canonical_media.id),
            exists(
                select(CatalogueMediaDerivative.id).where(
                    CatalogueMediaDerivative.catalogue_media_id == canonical_media.id,
                    CatalogueMediaDerivative.kind == "thumbnail",
                )
            ),
        )
    )


def _item_publication_event_exists() -> ColumnElement[bool]:
    return exists(
        select(CatalogueMediaItemPublication.id).where(
            CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id
        )
    )


def _cohort_scope_matches(publication: Any) -> ColumnElement[bool]:
    return or_(
        and_(
            publication.scope_kind == "manufacturer",
            publication.scope_key == sql_cast(CatalogueItem.manufacturer_id, String),
        ),
        and_(
            publication.scope_kind == "series",
            CatalogueItem.series_id.is_not(None),
            publication.scope_key == sql_cast(CatalogueItem.series_id, String),
            CatalogueSeries.editorial_state == "published",
        ),
        and_(
            publication.scope_kind == "presentation_group",
            exists(
                select(CataloguePresentationGroupItem.catalogue_item_id)
                .join(
                    CataloguePresentationGroup,
                    CataloguePresentationGroup.id
                    == CataloguePresentationGroupItem.presentation_group_id,
                )
                .correlate(publication, CatalogueItem)
                .where(
                    CataloguePresentationGroup.key == publication.scope_key,
                    CataloguePresentationGroup.editorial_state == "published",
                    CataloguePresentationGroupItem.catalogue_item_id == CatalogueItem.id,
                )
            ),
            or_(CatalogueItem.series_id.is_(None), CatalogueSeries.editorial_state == "published"),
        ),
    )


def _active_cohort_for_media() -> ColumnElement[bool]:
    return and_(
        ~_item_publication_event_exists(),
        exists(
            select(CatalogueMediaCohortPublicationItem.publication_id)
            .join(
                CatalogueMediaCohortPublication,
                CatalogueMediaCohortPublication.id
                == CatalogueMediaCohortPublicationItem.publication_id,
            )
            .where(
                CatalogueMediaCohortPublicationItem.catalogue_item_id
                == CatalogueMedia.catalogue_item_id,
                CatalogueMediaCohortPublicationItem.catalogue_media_id == CatalogueMedia.id,
                CatalogueMediaCohortPublication.revoked_at.is_(None),
                CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
            )
        ),
    )


def _valid_active_cohort_for_media() -> ColumnElement[bool]:
    member = aliased(CatalogueMediaCohortPublicationItem)
    publication = aliased(CatalogueMediaCohortPublication)
    selection = aliased(CatalogueItemMediaSelection)
    decision = aliased(CatalogueItemMediaDecision)
    canonical_media = aliased(CatalogueMedia)
    canonical_id = func.coalesce(CatalogueMedia.duplicate_of_id, CatalogueMedia.id)
    return and_(
        ~_item_publication_event_exists(),
        exists(
            select(member.publication_id)
            .join(publication, publication.id == member.publication_id)
            .join(selection, selection.id == member.selection_id)
            .join(decision, decision.id == member.decision_id)
            .join(canonical_media, canonical_media.id == canonical_id)
            .correlate(CatalogueMedia, CatalogueItem, CatalogueSeries)
            .where(
                member.catalogue_item_id == CatalogueMedia.catalogue_item_id,
                member.catalogue_media_id == CatalogueMedia.id,
                publication.revoked_at.is_(None),
                publication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
                _cohort_scope_matches(publication),
                member.content_sha256 == CatalogueMedia.content_sha256,
                selection.superseded_at.is_(None),
                selection.catalogue_item_id == member.catalogue_item_id,
                selection.catalogue_media_id == member.catalogue_media_id,
                selection.selection_fingerprint == member.selection_fingerprint,
                selection.content_sha256 == member.content_sha256,
                decision.superseded_at.is_(None),
                decision.decision == "suitable",
                decision.catalogue_item_id == member.catalogue_item_id,
                decision.catalogue_media_id == member.catalogue_media_id,
                decision.selection_fingerprint == member.selection_fingerprint,
                decision.content_sha256 == member.content_sha256,
                CatalogueMedia.processing_status == "approved",
                _rights_complete(),
                CatalogueMedia.review_fingerprint == _media_review_fingerprint_expression(),
                canonical_media.processing_status == "approved",
                _rights_complete(canonical_media),
                canonical_media.content_sha256 == member.content_sha256,
                canonical_media.review_fingerprint
                == _media_review_fingerprint_expression(canonical_media),
                exists(
                    select(CatalogueMediaDerivative.id).where(
                        CatalogueMediaDerivative.catalogue_media_id == canonical_media.id,
                        CatalogueMediaDerivative.kind == "thumbnail",
                    )
                ),
            )
        ),
    )


def _item_has_valid_cohort_publication() -> ColumnElement[bool]:
    """Return whether this candidate's item has a valid cohort-backed public image."""

    member = aliased(CatalogueMediaCohortPublicationItem)
    publication = aliased(CatalogueMediaCohortPublication)
    selection = aliased(CatalogueItemMediaSelection)
    decision = aliased(CatalogueItemMediaDecision)
    selected_media = aliased(CatalogueMedia)
    canonical_media = aliased(CatalogueMedia)
    canonical_id = func.coalesce(selected_media.duplicate_of_id, selected_media.id)
    return and_(
        ~_item_publication_event_exists(),
        exists(
            select(member.publication_id)
            .join(publication, publication.id == member.publication_id)
            .join(selected_media, selected_media.id == member.catalogue_media_id)
            .join(selection, selection.id == member.selection_id)
            .join(decision, decision.id == member.decision_id)
            .join(canonical_media, canonical_media.id == canonical_id)
            .where(
                member.catalogue_item_id == CatalogueMedia.catalogue_item_id,
                publication.revoked_at.is_(None),
                publication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
                _cohort_scope_matches(publication),
                member.content_sha256 == selected_media.content_sha256,
                selection.superseded_at.is_(None),
                selection.catalogue_item_id == member.catalogue_item_id,
                selection.catalogue_media_id == member.catalogue_media_id,
                selection.selection_fingerprint == member.selection_fingerprint,
                selection.content_sha256 == member.content_sha256,
                decision.superseded_at.is_(None),
                decision.decision == "suitable",
                decision.catalogue_item_id == member.catalogue_item_id,
                decision.catalogue_media_id == member.catalogue_media_id,
                decision.selection_fingerprint == member.selection_fingerprint,
                decision.content_sha256 == member.content_sha256,
                selected_media.processing_status == "approved",
                _rights_complete(selected_media),
                selected_media.review_fingerprint
                == _media_review_fingerprint_expression(selected_media),
                canonical_media.processing_status == "approved",
                _rights_complete(canonical_media),
                canonical_media.content_sha256 == member.content_sha256,
                canonical_media.review_fingerprint
                == _media_review_fingerprint_expression(canonical_media),
                exists(
                    select(CatalogueMediaDerivative.id).where(
                        CatalogueMediaDerivative.catalogue_media_id == canonical_media.id,
                        CatalogueMediaDerivative.kind == "thumbnail",
                    )
                ),
            )
        ),
    )


def _item_has_valid_publication() -> ColumnElement[bool]:
    return and_(
        CatalogueItem.editorial_state == "published",
        CatalogueItem.merged_into_id.is_(None),
        CatalogueManufacturer.editorial_state == "published",
        or_(
            and_(
                or_(
                    CatalogueItem.series_id.is_(None),
                    CatalogueSeries.editorial_state == "published",
                ),
                _item_has_valid_item_publication(),
            ),
            _item_has_valid_cohort_publication(),
        ),
    )


def _publication_history() -> ColumnElement[bool]:
    return or_(
        exists(
            select(CatalogueMediaItemPublication.id).where(
                CatalogueMediaItemPublication.catalogue_media_id == CatalogueMedia.id
            )
        ),
        exists(
            select(CatalogueMediaCohortPublicationItem.publication_id).where(
                CatalogueMediaCohortPublicationItem.catalogue_media_id == CatalogueMedia.id
            )
        ),
    )


def _revoked_publication_for_media() -> ColumnElement[bool]:
    latest_number = _latest_item_publication_number()
    previous_media = (
        select(CatalogueMediaItemPublication.catalogue_media_id)
        .where(
            CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id,
            CatalogueMediaItemPublication.event_type == "published",
            CatalogueMediaItemPublication.event_number < latest_number,
        )
        .order_by(CatalogueMediaItemPublication.event_number.desc())
        .limit(1)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    item_revoked = and_(
        exists(
            select(CatalogueMediaItemPublication.id).where(
                CatalogueMediaItemPublication.catalogue_item_id == CatalogueMedia.catalogue_item_id,
                CatalogueMediaItemPublication.event_number == latest_number,
                CatalogueMediaItemPublication.event_type == "revoked",
            )
        ),
        previous_media == CatalogueMedia.id,
    )
    cohort_revoked = and_(
        ~_item_publication_event_exists(),
        ~_active_cohort_for_media(),
        exists(
            select(CatalogueMediaCohortPublicationItem.publication_id)
            .join(
                CatalogueMediaCohortPublication,
                CatalogueMediaCohortPublication.id
                == CatalogueMediaCohortPublicationItem.publication_id,
            )
            .where(
                CatalogueMediaCohortPublicationItem.catalogue_item_id
                == CatalogueMedia.catalogue_item_id,
                CatalogueMediaCohortPublicationItem.catalogue_media_id == CatalogueMedia.id,
                CatalogueMediaCohortPublication.revoked_at.is_not(None),
            )
        ),
    )
    return or_(item_revoked, cohort_revoked)


def _derivatives_complete() -> ColumnElement[bool]:
    return (
        select(func.count(func.distinct(CatalogueMediaDerivative.kind)))
        .where(
            CatalogueMediaDerivative.catalogue_media_id == CatalogueMedia.id,
            CatalogueMediaDerivative.kind.in_(("thumbnail", "gallery", "detail")),
        )
        .correlate(CatalogueMedia)
        .scalar_subquery()
        == 3
    )


def _recorded_public_basis() -> ColumnElement[bool]:
    return or_(_latest_item_publication_for_media(), _active_cohort_for_media())


def relational_public_current() -> ColumnElement[bool]:
    """SQL public-projector parity for an exact candidate and its joined Catalogue context."""
    return and_(
        CatalogueItem.editorial_state == "published",
        CatalogueItem.merged_into_id.is_(None),
        CatalogueManufacturer.editorial_state == "published",
        or_(
            and_(
                or_(
                    CatalogueItem.series_id.is_(None),
                    CatalogueSeries.editorial_state == "published",
                ),
                _valid_latest_item_publication_for_media(),
            ),
            _valid_active_cohort_for_media(),
        ),
    )


def _effective_publication_expressions() -> dict[PublicationState, ColumnElement[bool]]:
    """Mutually exclusive candidate states using the public projector's precedence."""

    history = _publication_history()
    recorded = _recorded_public_basis()
    current = relational_public_current()
    revoked = and_(~current, _revoked_publication_for_media())
    return {
        "current": current,
        "stale": and_(recorded, ~current),
        "revoked": revoked,
        "historical": and_(history, ~current, ~recorded, ~revoked),
        "never": ~history,
    }


def _lineage_expressions() -> dict[Lineage, ColumnElement[bool]]:
    factory = exists(
        select(CatalogueIllustrationAttempt.id).where(
            CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id
        )
    )
    migration = exists(
        select(CatalogueItemMediaSelection.id).where(
            CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id,
            CatalogueItemMediaSelection.source == "migration",
        )
    )
    explicit_manual = exists(
        select(CatalogueItemMediaSelection.id).where(
            CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id,
            CatalogueItemMediaSelection.source == "manual_upload",
        )
    )
    quick = exists(
        select(CatalogueMediaQuickPublishIntent.id).where(
            CatalogueMediaQuickPublishIntent.catalogue_media_id == CatalogueMedia.id
        )
    )
    manual = and_(
        ~factory,
        ~migration,
        or_(explicit_manual, quick, CatalogueMedia.submitter_user_id.is_not(None)),
    )
    return {
        "factory": factory,
        "migration": and_(~factory, migration),
        "manual_upload": manual,
        "unknown": and_(~factory, ~migration, ~manual),
    }


def _quick_state(statuses: tuple[str, ...]) -> ColumnElement[bool]:
    return exists(
        select(CatalogueMediaQuickPublishIntent.id).where(
            CatalogueMediaQuickPublishIntent.catalogue_media_id == CatalogueMedia.id,
            CatalogueMediaQuickPublishIntent.status.in_(statuses),
        )
    )


def _batch_state(*, pending: bool) -> ColumnElement[bool]:
    latest_member_id = (
        select(CatalogueMediaBatchPublicationItem.id)
        .where(CatalogueMediaBatchPublicationItem.catalogue_media_id == CatalogueMedia.id)
        .order_by(
            CatalogueMediaBatchPublicationItem.created_at.desc(),
            CatalogueMediaBatchPublicationItem.id.desc(),
        )
        .limit(1)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    predicates: list[ColumnElement[bool]] = [
        CatalogueMediaBatchPublicationItem.id == latest_member_id,
    ]
    if pending:
        predicates.append(
            CatalogueMediaBatchPublicationItem.execution_state.in_(
                ("queued", "running", "verifying")
            )
        )
    else:
        predicates.append(
            CatalogueMediaBatchPublicationItem.result.in_(("stale", "blocked", "failed"))
        )
    return exists(select(CatalogueMediaBatchPublicationItem.id).where(*predicates))


def _attention_expressions() -> dict[AttentionReason, ColumnElement[bool]]:
    active_selection = _active_selection()
    has_valid_publication = _item_has_valid_publication()
    publication = _effective_publication_expressions()
    return {
        "processing_failed": CatalogueMedia.processing_status == "failed",
        "rights_incomplete": and_(
            CatalogueMedia.processing_status != "withdrawn",
            ~_rights_complete(),
        ),
        "review_needed": CatalogueMedia.processing_status.in_(("pending_review", "duplicate")),
        "missing_active_selection": and_(
            CatalogueMedia.processing_status == "approved",
            _latest_media(),
            ~_item_has_active_selection(),
        ),
        "stale_suitability": and_(
            active_selection,
            ~_current_decision("suitable"),
            ~_current_decision("replacement_required"),
        ),
        "rejected_replacement": or_(
            _current_decision("replacement_required"),
            and_(
                CatalogueMedia.processing_status == "rejected",
                _latest_media(),
                ~has_valid_publication,
            ),
        ),
        "stale_publication": publication["stale"],
        "quick_publish_pending": _quick_state(("awaiting_upload", "processing", "advancing")),
        "quick_publish_failed": _quick_state(("stale", "blocked", "failed", "verification_failed")),
        "batch_pending": _batch_state(pending=True),
        "batch_failed": _batch_state(pending=False),
    }


def _primary_attention_rank(
    expressions: dict[AttentionReason, ColumnElement[bool]],
) -> Any:
    return case(
        *((expressions[reason], rank) for reason, rank in _ATTENTION_RANK.items()),
        else_=len(_ATTENTION_REASONS),
    )


def _history_event(
    *,
    event_id: Any,
    item_id: Any,
    media_id: Any,
    event_type: Any,
    occurred_at: Any,
    source_rank: int,
    actor_user_id: Any,
    source_kind: str,
    source_id: Any,
    outcome: Any = None,
    actor_relationship: str = "performed_by",
    review_basis: Any = None,
) -> Select[Any]:
    return select(
        event_id.label("event_id"),
        item_id.label("catalogue_item_id"),
        media_id.label("media_id"),
        event_type.label("event_type"),
        occurred_at.label("occurred_at"),
        literal(source_rank).label("source_rank"),
        actor_user_id.label("actor_user_id"),
        literal(source_kind).label("source_kind"),
        sql_cast(source_id, String).label("source_id"),
        sql_cast(outcome, String).label("outcome"),
        literal(actor_relationship).label("actor_relationship"),
        sql_cast(review_basis, String).label("review_basis"),
    )


def _event_id(prefix: str, row_id: Any, suffix: str = "") -> Any:
    return func.concat(prefix, sql_cast(row_id, String), suffix)


def _history_selects() -> list[Select[Any]]:
    rows: list[Select[Any]] = [
        _history_event(
            event_id=_event_id("catalogue_media:", CatalogueMedia.id, ":submitted"),
            item_id=CatalogueMedia.original_target_catalogue_item_id,
            media_id=CatalogueMedia.id,
            event_type=literal("media.submitted"),
            occurred_at=CatalogueMedia.created_at,
            source_rank=30,
            actor_user_id=CatalogueMedia.submitter_user_id,
            source_kind="catalogue_media",
            source_id=CatalogueMedia.id,
            outcome=literal("submitted"),
        )
    ]
    moderation = {
        "catalogue_media.approved": "media.approved",
        "catalogue_media.rejected": "media.rejected",
        "catalogue_media.hidden": "media.hidden",
        "catalogue_media.unhidden": "media.unhidden",
        "catalogue_media.withdrawn": "media.withdrawn",
    }
    recorded_moderation = exists(
        select(AuditEvent.id).where(
            AuditEvent.resource_type == "catalogue_media",
            AuditEvent.resource_id == CatalogueMedia.id,
            AuditEvent.action.in_(tuple(moderation)),
        )
    )
    legacy_review_precedes_merge = exists(
        select(CatalogueMerge.id).where(
            CatalogueMerge.duplicate_item_id == CatalogueMedia.original_target_catalogue_item_id,
            CatalogueMerge.created_at >= CatalogueMedia.reviewed_at,
        )
    )
    rows.append(
        _history_event(
            event_id=_event_id("catalogue_media:", CatalogueMedia.id, ":reviewed"),
            item_id=CatalogueMedia.original_target_catalogue_item_id,
            media_id=CatalogueMedia.id,
            event_type=case(
                (CatalogueMedia.processing_status == "approved", "media.approved"),
                else_="media.rejected",
            ),
            occurred_at=CatalogueMedia.reviewed_at,
            source_rank=31,
            actor_user_id=CatalogueMedia.reviewer_user_id,
            source_kind="catalogue_media",
            source_id=CatalogueMedia.id,
            outcome=CatalogueMedia.processing_status,
            review_basis=literal("legacy_current_state"),
        ).where(
            CatalogueMedia.reviewed_at.is_not(None),
            CatalogueMedia.processing_status.in_(("approved", "rejected")),
            or_(
                CatalogueMedia.catalogue_item_id
                == CatalogueMedia.original_target_catalogue_item_id,
                legacy_review_precedes_merge,
            ),
            ~recorded_moderation,
        )
    )
    recorded_item_id = AuditEvent.metadata_json["catalogue_item_id"].astext
    recorded_item = aliased(CatalogueItem)
    rows.append(
        _history_event(
            event_id=_event_id("audit_event:", AuditEvent.id),
            item_id=recorded_item.id,
            media_id=CatalogueMedia.id,
            event_type=case(moderation, value=AuditEvent.action),
            occurred_at=AuditEvent.created_at,
            source_rank=32,
            actor_user_id=AuditEvent.actor_user_id,
            source_kind="audit_event",
            source_id=AuditEvent.id,
            outcome=case(moderation, value=AuditEvent.action),
        )
        .join(CatalogueMedia, CatalogueMedia.id == AuditEvent.resource_id)
        .join(recorded_item, sql_cast(recorded_item.id, String) == recorded_item_id)
        .where(
            AuditEvent.resource_type == "catalogue_media",
            AuditEvent.action.in_(tuple(moderation)),
        )
    )
    rows.append(
        _history_event(
            event_id=_event_id("audit_event:", AuditEvent.id),
            item_id=CatalogueMedia.catalogue_item_id,
            media_id=CatalogueMedia.id,
            event_type=case(moderation, value=AuditEvent.action),
            occurred_at=AuditEvent.created_at,
            source_rank=32,
            actor_user_id=AuditEvent.actor_user_id,
            source_kind="audit_event",
            source_id=AuditEvent.id,
            outcome=case(moderation, value=AuditEvent.action),
            review_basis=literal("legacy_unmoved_audit"),
        )
        .join(CatalogueMedia, CatalogueMedia.id == AuditEvent.resource_id)
        .where(
            CatalogueMedia.catalogue_item_id == CatalogueMedia.original_target_catalogue_item_id,
            recorded_item_id.is_(None),
            AuditEvent.resource_type == "catalogue_media",
            AuditEvent.action.in_(tuple(moderation)),
        )
    )
    rows.extend(
        [
            _history_event(
                event_id=_event_id("media_selection:", CatalogueItemMediaSelection.id),
                item_id=CatalogueItemMediaSelection.catalogue_item_id,
                media_id=CatalogueItemMediaSelection.catalogue_media_id,
                event_type=literal("media.selected"),
                occurred_at=CatalogueItemMediaSelection.created_at,
                source_rank=33,
                actor_user_id=CatalogueItemMediaSelection.selected_by_user_id,
                source_kind="catalogue_item_media_selection",
                source_id=CatalogueItemMediaSelection.id,
                outcome=literal("selected"),
            ),
            _history_event(
                event_id=_event_id("media_decision:", CatalogueItemMediaDecision.id),
                item_id=CatalogueItemMediaDecision.catalogue_item_id,
                media_id=CatalogueItemMediaDecision.catalogue_media_id,
                event_type=literal("media.suitability_recorded"),
                occurred_at=CatalogueItemMediaDecision.created_at,
                source_rank=34,
                actor_user_id=CatalogueItemMediaDecision.reviewer_user_id,
                source_kind="catalogue_item_media_decision",
                source_id=CatalogueItemMediaDecision.id,
                outcome=CatalogueItemMediaDecision.decision,
            ),
            _history_event(
                event_id=_event_id("item_publication:", CatalogueMediaItemPublication.id),
                item_id=CatalogueMediaItemPublication.catalogue_item_id,
                media_id=CatalogueMediaItemPublication.catalogue_media_id,
                event_type=case(
                    (
                        CatalogueMediaItemPublication.event_type == "published",
                        "publication.item_published",
                    ),
                    else_="publication.item_revoked",
                ),
                occurred_at=CatalogueMediaItemPublication.created_at,
                source_rank=40,
                actor_user_id=CatalogueMediaItemPublication.actor_user_id,
                source_kind="catalogue_media_item_publication",
                source_id=CatalogueMediaItemPublication.id,
                outcome=CatalogueMediaItemPublication.event_type,
            ),
        ]
    )
    cohort_join = CatalogueMediaCohortPublicationItem.__table__.join(
        CatalogueMediaCohortPublication,
        CatalogueMediaCohortPublication.id == CatalogueMediaCohortPublicationItem.publication_id,
    )
    rows.extend(
        [
            _history_event(
                event_id=func.concat(
                    "cohort_publication:",
                    sql_cast(CatalogueMediaCohortPublication.id, String),
                    ":item:",
                    sql_cast(CatalogueMediaCohortPublicationItem.catalogue_item_id, String),
                    ":published",
                ),
                item_id=CatalogueMediaCohortPublicationItem.catalogue_item_id,
                media_id=CatalogueMediaCohortPublicationItem.catalogue_media_id,
                event_type=literal("publication.cohort_published"),
                occurred_at=CatalogueMediaCohortPublication.published_at,
                source_rank=41,
                actor_user_id=CatalogueMediaCohortPublication.published_by_user_id,
                source_kind="catalogue_media_cohort_publication",
                source_id=CatalogueMediaCohortPublication.id,
                outcome=literal("published"),
            ).select_from(cohort_join),
            _history_event(
                event_id=func.concat(
                    "cohort_publication:",
                    sql_cast(CatalogueMediaCohortPublication.id, String),
                    ":item:",
                    sql_cast(CatalogueMediaCohortPublicationItem.catalogue_item_id, String),
                    ":revoked",
                ),
                item_id=CatalogueMediaCohortPublicationItem.catalogue_item_id,
                media_id=CatalogueMediaCohortPublicationItem.catalogue_media_id,
                event_type=literal("publication.cohort_revoked"),
                occurred_at=CatalogueMediaCohortPublication.revoked_at,
                source_rank=42,
                actor_user_id=CatalogueMediaCohortPublication.revoked_by_user_id,
                source_kind="catalogue_media_cohort_publication",
                source_id=CatalogueMediaCohortPublication.id,
                outcome=literal("revoked"),
            )
            .select_from(cohort_join)
            .where(CatalogueMediaCohortPublication.revoked_at.is_not(None)),
        ]
    )
    rows.append(
        _history_event(
            event_id=_event_id("quick_publish_step:", CatalogueMediaQuickPublishStep.id),
            item_id=CatalogueMediaQuickPublishIntent.catalogue_item_id,
            media_id=CatalogueMediaQuickPublishIntent.catalogue_media_id,
            event_type=literal("automation.quick_step"),
            occurred_at=CatalogueMediaQuickPublishStep.created_at,
            source_rank=51,
            actor_user_id=CatalogueMediaQuickPublishIntent.owner_user_id,
            source_kind="catalogue_media_quick_publish_step",
            source_id=CatalogueMediaQuickPublishStep.id,
            outcome=CatalogueMediaQuickPublishStep.status,
            actor_relationship="authorized_by",
        ).join(
            CatalogueMediaQuickPublishIntent,
            CatalogueMediaQuickPublishIntent.id == CatalogueMediaQuickPublishStep.intent_id,
        )
    )
    batch_join = CatalogueMediaBatchPublicationItem.__table__.join(
        CatalogueMediaBatchPublication,
        CatalogueMediaBatchPublication.id == CatalogueMediaBatchPublicationItem.batch_id,
    )
    rows.append(
        _history_event(
            event_id=_event_id(
                "batch_publication_item:", CatalogueMediaBatchPublicationItem.id, ":result"
            ),
            item_id=CatalogueMediaBatchPublicationItem.catalogue_item_id,
            media_id=CatalogueMediaBatchPublicationItem.catalogue_media_id,
            event_type=literal("automation.batch_result"),
            occurred_at=CatalogueMediaBatchPublicationItem.completed_at,
            source_rank=53,
            actor_user_id=CatalogueMediaBatchPublication.owner_user_id,
            source_kind="catalogue_media_batch_publication_item",
            source_id=CatalogueMediaBatchPublicationItem.id,
            outcome=CatalogueMediaBatchPublicationItem.result,
            actor_relationship="authorized_by",
        )
        .select_from(batch_join)
        .where(CatalogueMediaBatchPublicationItem.completed_at.is_not(None))
    )
    return rows


def _model_context(
    item: CatalogueItem,
    manufacturer_name: str,
    series_name: str | None,
    *,
    locale: str,
) -> MediaAuditModelContext:
    return MediaAuditModelContext(
        id=item.id,
        name=catalogue_item_display_name(item, locale),
        manufacturer_id=item.manufacturer_id,
        manufacturer_name=manufacturer_name,
        series_id=item.series_id,
        series_name=series_name,
        editorial_state=item.editorial_state,
        is_tombstone=item.merged_into_id is not None,
        survivor_item_id=item.merged_into_id,
    )


def _lineage_for(
    media: CatalogueMedia,
    *,
    factory_ids: set[UUID],
    selection_sources: set[str],
    quick_ids: set[UUID],
) -> Lineage:
    if media.id in factory_ids:
        return "factory"
    if "migration" in selection_sources:
        return "migration"
    if "manual_upload" in selection_sources or media.id in quick_ids or media.submitter_user_id:
        return "manual_upload"
    return "unknown"


def _selection_state_for(
    media: CatalogueMedia,
    active: CatalogueItemMediaSelection | None,
    history: list[CatalogueItemMediaSelection],
) -> tuple[SelectionState, UUID | None]:
    if active is not None and active.catalogue_media_id == media.id:
        return "active", active.id
    if history:
        return "historical", history[-1].id
    return "unselected", None


def _suitability_state_for(
    media: CatalogueMedia,
    active_selection: CatalogueItemMediaSelection | None,
    active_decision: CatalogueItemMediaDecision | None,
    history: list[CatalogueItemMediaDecision],
) -> tuple[SuitabilityState, UUID | None]:
    if (
        active_selection is not None
        and active_selection.catalogue_media_id == media.id
        and active_decision is not None
        and active_decision.catalogue_media_id == media.id
        and active_decision.selection_fingerprint == active_selection.selection_fingerprint
        and active_decision.content_sha256 == active_selection.content_sha256
        and media.content_sha256 == active_selection.content_sha256
    ):
        return cast(SuitabilityState, active_decision.decision), active_decision.id
    if history or (
        active_selection is not None and active_selection.catalogue_media_id == media.id
    ):
        return "stale", history[-1].id if history else None
    return "none", None


def _publication_state_for(
    media: CatalogueMedia,
    *,
    current_public_media_id: UUID | None,
    item_events: list[CatalogueMediaItemPublication],
    cohort_rows: list[tuple[CatalogueMediaCohortPublicationItem, CatalogueMediaCohortPublication]],
) -> tuple[PublicationState, UUID | None]:
    if current_public_media_id == media.id:
        item_event = next(
            (
                row
                for row in reversed(item_events)
                if row.event_type == "published" and row.catalogue_media_id == media.id
            ),
            None,
        )
        cohort = next(
            (
                publication
                for member, publication in reversed(cohort_rows)
                if member.catalogue_media_id == media.id and publication.revoked_at is None
            ),
            None,
        )
        return "current", item_event.id if item_event is not None else cohort.id if cohort else None
    latest = item_events[-1] if item_events else None
    if (
        latest is not None
        and latest.event_type == "published"
        and latest.catalogue_media_id == media.id
    ):
        return "stale", latest.id
    if latest is not None and latest.event_type == "revoked":
        previous = next(
            (row for row in reversed(item_events[:-1]) if row.event_type == "published"),
            None,
        )
        if previous is not None and previous.catalogue_media_id == media.id:
            return "revoked", latest.id
    matching_cohorts = [
        (member, publication)
        for member, publication in cohort_rows
        if member.catalogue_media_id == media.id
    ]
    if item_events:
        historical = next(
            (
                row
                for row in reversed(item_events)
                if row.event_type == "published" and row.catalogue_media_id == media.id
            ),
            None,
        )
        if historical is not None:
            return "historical", historical.id
        if matching_cohorts:
            return "historical", matching_cohorts[-1][1].id
        return "never", None
    active_cohort = next(
        (
            publication
            for _member, publication in reversed(matching_cohorts)
            if publication.revoked_at is None
        ),
        None,
    )
    if active_cohort is not None:
        return ("historical" if item_events else "stale"), active_cohort.id
    revoked_cohort = next(
        (
            publication
            for _member, publication in reversed(matching_cohorts)
            if publication.revoked_at is not None
        ),
        None,
    )
    if revoked_cohort is not None:
        return "revoked", revoked_cohort.id
    return "never", None


_SAFE_MEDIA_ERRORS = frozenset(
    {
        "CATALOGUE_MEDIA_TARGET_CHANGED",
        "CATALOGUE_MEDIA_UPLOAD_EXPIRED",
        "MEDIA_ANIMATED_NOT_SUPPORTED",
        "MEDIA_CORRUPT",
        "MEDIA_DIMENSION_TOO_LARGE",
        "MEDIA_EMPTY_TRANSPARENCY",
        "MEDIA_FILE_TOO_LARGE",
        "MEDIA_HEIF_DISABLED",
        "MEDIA_IMAGE_TOO_LARGE",
        "MEDIA_TYPE_MISMATCH",
        "MEDIA_UNSUPPORTED_FORMAT",
    }
)


def _safe_media_error(value: str | None) -> str | None:
    if value is None:
        return None
    return value if value in _SAFE_MEDIA_ERRORS else "CATALOGUE_MEDIA_PROCESSING_FAILED"


@router.get("", response_model=MediaAuditPage)
async def catalogue_media_audit(
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    view: AuditView = "images",
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    cursor: Annotated[str | None, Query(max_length=2048)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    manufacturer_id: UUID | None = None,
    series_id: UUID | None = None,
    item_id: UUID | None = None,
    media_id: UUID | None = None,
    source: Lineage | None = None,
    technical_state: TechnicalState | None = None,
    rights: RightsState | None = None,
    selected: SelectionState | None = None,
    suitability: SuitabilityState | None = None,
    publication: PublicationState | None = None,
    attention_reason: AttentionReason | None = None,
    orchestration: OrchestrationState | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> MediaAuditPage:
    locale = requested_locale(request, auth.user.preferred_locale)
    _validate_dates(date_from, date_to)
    date_from_utc = _utc_query_timestamp(date_from)
    date_to_utc = _utc_query_timestamp(date_to)
    if view == "images" and attention_reason is not None:
        raise auth_error("CATALOGUE_MEDIA_AUDIT_FILTER_INCOMPATIBLE", 422)

    normalized_query: str | None = None
    if q and q.strip():
        try:
            normalized_query = normalize_catalogue_search_text(q)
        except ValueError as exc:
            raise auth_error("CATALOGUE_QUERY_INVALID", 422) from exc

    filter_values: dict[str, object] = {
        "q": normalized_query,
        "manufacturer_id": str(manufacturer_id) if manufacturer_id else None,
        "series_id": str(series_id) if series_id else None,
        "item_id": str(item_id) if item_id else None,
        "media_id": str(media_id) if media_id else None,
        "source": source,
        "technical_state": technical_state,
        "rights": rights,
        "selected": selected,
        "suitability": suitability,
        "publication": publication,
        "attention_reason": attention_reason,
        "orchestration": orchestration,
        "date_from": date_from_utc.isoformat() if date_from_utc else None,
        "date_to": date_to_utc.isoformat() if date_to_utc else None,
    }
    context_digest = _filter_digest(view, filter_values)

    attention = _attention_expressions()
    attention_rank = _primary_attention_rank(attention)
    predicates: list[ColumnElement[bool]] = []
    if normalized_query is not None:
        predicates.append(catalogue_search_predicate(normalized_query))
    if manufacturer_id is not None:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    if series_id is not None:
        predicates.append(CatalogueItem.series_id == series_id)
    if item_id is not None:
        predicates.append(
            or_(
                CatalogueMedia.catalogue_item_id == item_id,
                CatalogueMedia.original_target_catalogue_item_id == item_id,
            )
        )
    if media_id is not None:
        predicates.append(CatalogueMedia.id == media_id)
    if source is not None:
        predicates.append(_lineage_expressions()[source])
    if technical_state is not None:
        predicates.append(CatalogueMedia.processing_status == technical_state)
    if rights is not None:
        predicates.append(_rights_complete() if rights == "complete" else ~_rights_complete())
    if selected is not None:
        active = _active_selection()
        history = _selection_history()
        predicates.append(
            {
                "active": active,
                "historical": and_(history, ~active),
                "unselected": ~history,
            }[selected]
        )
    if suitability is not None:
        predicates.append(
            {
                "suitable": _current_decision("suitable"),
                "replacement_required": _current_decision("replacement_required"),
                "stale": and_(
                    or_(_decision_history(), _active_selection()),
                    ~_current_decision("suitable"),
                    ~_current_decision("replacement_required"),
                ),
                "none": and_(~_decision_history(), ~_active_selection()),
            }[suitability]
        )
    if publication is not None:
        predicates.append(_effective_publication_expressions()[publication])
    if orchestration is not None:
        quick_pending = _quick_state(("awaiting_upload", "processing", "advancing"))
        quick_failed = _quick_state(("stale", "blocked", "failed", "verification_failed"))
        batch_pending = _batch_state(pending=True)
        batch_failed = _batch_state(pending=False)
        predicates.append(
            {
                "quick_publish_pending": quick_pending,
                "quick_publish_failed": quick_failed,
                "batch_pending": batch_pending,
                "batch_failed": batch_failed,
                "none": and_(~quick_pending, ~quick_failed, ~batch_pending, ~batch_failed),
            }[orchestration]
        )
    if date_from_utc is not None:
        predicates.append(CatalogueMedia.created_at >= date_from_utc)
    if date_to_utc is not None:
        predicates.append(CatalogueMedia.created_at <= date_to_utc)
    if view == "attention":
        predicates.append(or_(*(attention.values())))
        if attention_reason is not None:
            predicates.append(attention[attention_reason])

    cursor_rank: int | None = None
    cursor_created: datetime | None = None
    cursor_id: UUID | None = None
    if cursor is not None:
        cursor_rank, cursor_created, cursor_id = _decode_audit_cursor(
            cursor,
            view=view,
            filter_digest=context_digest,
        )
        older = or_(
            CatalogueMedia.created_at < cursor_created,
            and_(CatalogueMedia.created_at == cursor_created, CatalogueMedia.id < cursor_id),
        )
        if view == "images":
            predicates.append(older)
        else:
            if cursor_rank is None:
                raise auth_error("CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID", 422)
            predicates.append(
                or_(attention_rank > cursor_rank, and_(attention_rank == cursor_rank, older))
            )

    selected_columns = [
        CatalogueMedia,
        CatalogueItem,
        catalogue_context_name_expression(CatalogueManufacturer, locale).label("manufacturer_name"),
        catalogue_context_name_expression(CatalogueSeries, locale).label("series_name"),
        attention_rank.label("attention_rank"),
        *(expression.label(f"attention_{reason}") for reason, expression in attention.items()),
    ]
    statement = (
        select(*selected_columns)
        .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .where(*predicates)
    )
    if view == "attention":
        statement = statement.order_by(
            attention_rank,
            CatalogueMedia.created_at.desc(),
            CatalogueMedia.id.desc(),
        )
    else:
        statement = statement.order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
    if view == "attention":
        # The derived reason CASE intentionally combines several independent
        # fail-closed predicates. On medium audit sets PostgreSQL's JIT compile
        # cost is materially higher than executing this bounded read, so keep
        # JIT disabled only for this request transaction.
        await session.execute(text("SET LOCAL jit = off"))
    scanned = (await session.execute(statement.limit(limit + 1))).all()
    has_more = len(scanned) > limit
    scanned_page = scanned[:limit]
    if not scanned_page:
        return MediaAuditPage(view=view, items=[], next_cursor=None, returned_count=0)

    media_rows = [cast(CatalogueMedia, row[0]) for row in scanned_page]
    media_ids = [row.id for row in media_rows]
    current_item_ids = list(dict.fromkeys(row.catalogue_item_id for row in media_rows))
    original_item_ids = list(
        dict.fromkeys(row.original_target_catalogue_item_id for row in media_rows)
    )
    all_item_ids = list(dict.fromkeys([*current_item_ids, *original_item_ids]))

    original_context_rows = (
        await session.execute(
            select(
                CatalogueItem,
                catalogue_context_name_expression(CatalogueManufacturer, locale),
                catalogue_context_name_expression(CatalogueSeries, locale),
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(CatalogueItem.id.in_(all_item_ids))
        )
    ).all()
    context_by_item = {
        item.id: (item, manufacturer_name, series_name)
        for item, manufacturer_name, series_name in original_context_rows
    }
    selection_rows = list(
        await session.scalars(
            select(CatalogueItemMediaSelection)
            .where(CatalogueItemMediaSelection.catalogue_media_id.in_(media_ids))
            .order_by(
                CatalogueItemMediaSelection.catalogue_media_id,
                CatalogueItemMediaSelection.created_at,
                CatalogueItemMediaSelection.id,
            )
        )
    )
    selections_by_media: dict[UUID, list[CatalogueItemMediaSelection]] = {}
    active_selection_by_item: dict[UUID, CatalogueItemMediaSelection] = {}
    selection_sources_by_media: dict[UUID, set[str]] = {}
    for selection_row in selection_rows:
        selections_by_media.setdefault(selection_row.catalogue_media_id, []).append(selection_row)
        selection_sources_by_media.setdefault(selection_row.catalogue_media_id, set()).add(
            selection_row.source
        )
        if (
            selection_row.superseded_at is None
            and selection_row.catalogue_item_id in current_item_ids
        ):
            active_selection_by_item[selection_row.catalogue_item_id] = selection_row
    decision_rows = list(
        await session.scalars(
            select(CatalogueItemMediaDecision)
            .where(CatalogueItemMediaDecision.catalogue_media_id.in_(media_ids))
            .order_by(
                CatalogueItemMediaDecision.catalogue_media_id,
                CatalogueItemMediaDecision.created_at,
                CatalogueItemMediaDecision.id,
            )
        )
    )
    decisions_by_media: dict[UUID, list[CatalogueItemMediaDecision]] = {}
    active_decision_by_item: dict[UUID, CatalogueItemMediaDecision] = {}
    for decision_row in decision_rows:
        decisions_by_media.setdefault(decision_row.catalogue_media_id, []).append(decision_row)
        if (
            decision_row.superseded_at is None
            and decision_row.catalogue_item_id in current_item_ids
        ):
            active_decision_by_item[decision_row.catalogue_item_id] = decision_row
    item_publication_rows = list(
        await session.scalars(
            select(CatalogueMediaItemPublication)
            .where(CatalogueMediaItemPublication.catalogue_item_id.in_(all_item_ids))
            .order_by(
                CatalogueMediaItemPublication.catalogue_item_id,
                CatalogueMediaItemPublication.event_number,
            )
        )
    )
    publications_by_item: dict[UUID, list[CatalogueMediaItemPublication]] = {}
    for publication_row in item_publication_rows:
        publications_by_item.setdefault(publication_row.catalogue_item_id, []).append(
            publication_row
        )
    cohort_rows = (
        await session.execute(
            select(CatalogueMediaCohortPublicationItem, CatalogueMediaCohortPublication)
            .join(
                CatalogueMediaCohortPublication,
                CatalogueMediaCohortPublication.id
                == CatalogueMediaCohortPublicationItem.publication_id,
            )
            .where(
                CatalogueMediaCohortPublicationItem.catalogue_item_id.in_(all_item_ids),
                CatalogueMediaCohortPublicationItem.catalogue_media_id.in_(media_ids),
            )
            .order_by(CatalogueMediaCohortPublication.published_at)
        )
    ).all()
    cohorts_by_item: dict[
        UUID,
        list[tuple[CatalogueMediaCohortPublicationItem, CatalogueMediaCohortPublication]],
    ] = {}
    for member, publication_row in cohort_rows:
        cohorts_by_item.setdefault(member.catalogue_item_id, []).append((member, publication_row))
    quick_rows = list(
        await session.scalars(
            select(CatalogueMediaQuickPublishIntent).where(
                CatalogueMediaQuickPublishIntent.catalogue_media_id.in_(media_ids)
            )
        )
    )
    quick_by_media = {row.catalogue_media_id: row for row in quick_rows}
    batch_rows = (
        await session.execute(
            select(CatalogueMediaBatchPublicationItem, CatalogueMediaBatchPublication)
            .join(
                CatalogueMediaBatchPublication,
                CatalogueMediaBatchPublication.id == CatalogueMediaBatchPublicationItem.batch_id,
            )
            .where(CatalogueMediaBatchPublicationItem.catalogue_media_id.in_(media_ids))
            .order_by(
                CatalogueMediaBatchPublicationItem.catalogue_media_id,
                CatalogueMediaBatchPublicationItem.created_at.desc(),
                CatalogueMediaBatchPublicationItem.id.desc(),
            )
        )
    ).all()
    batch_by_media: dict[
        UUID, tuple[CatalogueMediaBatchPublicationItem, CatalogueMediaBatchPublication]
    ] = {}
    for member, batch in batch_rows:
        if member.catalogue_media_id is not None:
            batch_by_media.setdefault(member.catalogue_media_id, (member, batch))
    factory_ids = {
        candidate_id
        for candidate_id in await session.scalars(
            select(CatalogueIllustrationAttempt.catalogue_media_id).where(
                CatalogueIllustrationAttempt.catalogue_media_id.in_(media_ids)
            )
        )
        if candidate_id is not None
    }
    thumbnail_ids = set(
        await session.scalars(
            select(CatalogueMediaDerivative.catalogue_media_id).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(media_ids),
                CatalogueMediaDerivative.kind == "thumbnail",
            )
        )
    )
    public_rows = await approved_primary_rows(
        session,
        current_item_ids,
        derivative_kind="thumbnail",
    )
    public_media_by_item = {item: row[0].id for item, row in public_rows.items()}

    response_items: list[MediaAuditItem] = []
    for raw in scanned_page:
        media = cast(CatalogueMedia, raw[0])
        item = cast(CatalogueItem, raw[1])
        manufacturer_name = cast(str, raw[2])
        series_name = cast(str | None, raw[3])
        mapping = raw._mapping
        original_loaded = context_by_item[media.original_target_catalogue_item_id]
        original_item, original_manufacturer, original_series = original_loaded
        original_model = _model_context(
            original_item,
            original_manufacturer,
            original_series,
            locale=locale,
        )
        active_selection = active_selection_by_item.get(media.catalogue_item_id)
        selection_history = selections_by_media.get(media.id, [])
        selection_state, selection_id_value = _selection_state_for(
            media,
            active_selection,
            selection_history,
        )
        active_decision = active_decision_by_item.get(media.catalogue_item_id)
        decision_history = decisions_by_media.get(media.id, [])
        suitability_state, decision_id_value = _suitability_state_for(
            media,
            active_selection,
            active_decision,
            decision_history,
        )
        publication_state, publication_id_value = _publication_state_for(
            media,
            current_public_media_id=public_media_by_item.get(media.catalogue_item_id),
            item_events=publications_by_item.get(media.catalogue_item_id, []),
            cohort_rows=cohorts_by_item.get(media.catalogue_item_id, []),
        )
        if (
            publication_state == "never"
            and media.original_target_catalogue_item_id != media.catalogue_item_id
        ):
            publication_state, publication_id_value = _publication_state_for(
                media,
                current_public_media_id=None,
                item_events=publications_by_item.get(media.original_target_catalogue_item_id, []),
                cohort_rows=cohorts_by_item.get(media.original_target_catalogue_item_id, []),
            )
            if publication_state == "current":
                publication_state = "historical"
        quick = quick_by_media.get(media.id)
        batch_pair = batch_by_media.get(media.id)
        attention_reasons = [
            reason for reason in _ATTENTION_REASONS if bool(mapping[f"attention_{reason}"])
        ]
        preview = MediaAuditPreview(state="missing")
        if media.id in thumbnail_ids:
            preview = MediaAuditPreview(
                state="available",
                url=str(
                    request.app.url_path_for(
                        "catalogue_timeline_preview",
                        catalogue_item_id=str(media.catalogue_item_id),
                        catalogue_media_id=str(media.id),
                    )
                ),
            )
        response_items.append(
            MediaAuditItem(
                media_id=media.id,
                current_item=_model_context(
                    item,
                    manufacturer_name,
                    series_name,
                    locale=locale,
                ),
                original_item=MediaAuditOriginalContext(
                    id=original_model.id,
                    name=original_model.name,
                    is_tombstone=original_model.is_tombstone,
                    survivor_item_id=original_model.survivor_item_id,
                ),
                moved_after_merge=media.catalogue_item_id
                != media.original_target_catalogue_item_id,
                created_at=media.created_at,
                updated_at=media.updated_at,
                technical_state=cast(TechnicalState, media.processing_status),
                error_code=_safe_media_error(media.error_code),
                content_kind=media.content_kind,
                media_type=media.media_type,
                width=media.width,
                height=media.height,
                duplicate_of_id=media.duplicate_of_id,
                lineage=_lineage_for(
                    media,
                    factory_ids=factory_ids,
                    selection_sources=selection_sources_by_media.get(media.id, set()),
                    quick_ids=set(quick_by_media),
                ),
                rights_state="complete" if _rights_complete_value(media) else "incomplete",
                relationship=MediaAuditRelationship(
                    selection_state=selection_state,
                    selection_id=selection_id_value,
                    suitability_state=suitability_state,
                    decision_id=decision_id_value,
                    publication_state=publication_state,
                    publication_id=publication_id_value,
                    currently_public=public_media_by_item.get(media.catalogue_item_id) == media.id,
                    quick_publish_state=quick.status if quick else None,
                    batch_state=batch_pair[0].execution_state if batch_pair else None,
                    batch_result=batch_pair[0].result if batch_pair else None,
                ),
                attention_reasons=attention_reasons,
                preview=preview,
            )
        )

    last = scanned_page[-1]
    next_cursor = None
    if has_more:
        payload: dict[str, object] = {
            "v": 1,
            "kind": view,
            "filter": context_digest,
            "created_at": cast(CatalogueMedia, last[0]).created_at.isoformat(),
            "id": str(cast(CatalogueMedia, last[0]).id),
        }
        if view == "attention":
            payload["rank"] = int(last._mapping["attention_rank"])
        next_cursor = _encoded_cursor(payload)
    return MediaAuditPage(
        view=view,
        items=response_items,
        next_cursor=next_cursor,
        returned_count=len(response_items),
    )


@router.get("/history", response_model=MediaAuditHistoryPage)
async def catalogue_media_audit_history(
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    cursor: Annotated[str | None, Query(max_length=2048)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    manufacturer_id: UUID | None = None,
    series_id: UUID | None = None,
    item_id: UUID | None = None,
    media_id: UUID | None = None,
    source: Lineage | None = None,
    event_type: Annotated[list[str] | None, Query()] = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    technical_state: TechnicalState | None = None,
    rights: RightsState | None = None,
    selected: SelectionState | None = None,
    suitability: SuitabilityState | None = None,
    publication: PublicationState | None = None,
    attention_reason: AttentionReason | None = None,
    orchestration: OrchestrationState | None = None,
) -> MediaAuditHistoryPage:
    locale = requested_locale(request, auth.user.preferred_locale)
    _validate_dates(date_from, date_to)
    date_from_utc = _utc_query_timestamp(date_from)
    date_to_utc = _utc_query_timestamp(date_to)
    if any(
        value is not None
        for value in (
            technical_state,
            rights,
            selected,
            suitability,
            publication,
            attention_reason,
            orchestration,
        )
    ):
        raise auth_error("CATALOGUE_MEDIA_AUDIT_FILTER_INCOMPATIBLE", 422)
    requested_types = tuple(dict.fromkeys(event_type or ()))
    if any(value not in _HISTORY_TYPES for value in requested_types):
        raise auth_error("CATALOGUE_MEDIA_AUDIT_FILTER_INVALID", 422)
    normalized_query: str | None = None
    if q and q.strip():
        try:
            normalized_query = normalize_catalogue_search_text(q)
        except ValueError as exc:
            raise auth_error("CATALOGUE_QUERY_INVALID", 422) from exc
    filter_values: dict[str, object] = {
        "q": normalized_query,
        "manufacturer_id": str(manufacturer_id) if manufacturer_id else None,
        "series_id": str(series_id) if series_id else None,
        "item_id": str(item_id) if item_id else None,
        "media_id": str(media_id) if media_id else None,
        "source": source,
        "event_type": sorted(requested_types),
        "date_from": date_from_utc.isoformat() if date_from_utc else None,
        "date_to": date_to_utc.isoformat() if date_to_utc else None,
    }
    context_digest = _filter_digest("history", filter_values)
    events = union_all(*_history_selects()).subquery("media_audit_history")
    predicates: list[ColumnElement[bool]] = [events.c.occurred_at.is_not(None)]
    if normalized_query is not None:
        predicates.append(catalogue_search_predicate(normalized_query))
    if manufacturer_id is not None:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    if series_id is not None:
        predicates.append(CatalogueItem.series_id == series_id)
    if item_id is not None:
        predicates.append(events.c.catalogue_item_id == item_id)
    if media_id is not None:
        predicates.append(events.c.media_id == media_id)
    if requested_types:
        predicates.append(events.c.event_type.in_(requested_types))
    if date_from_utc is not None:
        predicates.append(events.c.occurred_at >= date_from_utc)
    if date_to_utc is not None:
        predicates.append(events.c.occurred_at <= date_to_utc)
    if source is not None:
        predicates.append(
            exists(
                select(CatalogueMedia.id).where(
                    CatalogueMedia.id == events.c.media_id,
                    _lineage_expressions()[source],
                )
            )
        )
    if cursor is not None:
        occurred_at, rank, event_id_value = _decode_history_cursor(
            cursor,
            filter_digest=context_digest,
        )
        predicates.append(
            or_(
                events.c.occurred_at < occurred_at,
                and_(
                    events.c.occurred_at == occurred_at,
                    events.c.source_rank < rank,
                ),
                and_(
                    events.c.occurred_at == occurred_at,
                    events.c.source_rank == rank,
                    events.c.event_id < event_id_value,
                ),
            )
        )
    statement = (
        select(
            events,
            CatalogueItem,
            catalogue_context_name_expression(CatalogueManufacturer, locale).label(
                "manufacturer_name"
            ),
            catalogue_context_name_expression(CatalogueSeries, locale).label("series_name"),
        )
        .join(CatalogueItem, CatalogueItem.id == events.c.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .where(*predicates)
        .order_by(
            events.c.occurred_at.desc(),
            events.c.source_rank.desc(),
            events.c.event_id.desc(),
        )
        .limit(limit + 1)
    )
    scanned = (await session.execute(statement)).all()
    has_more = len(scanned) > limit
    page = scanned[:limit]
    if not page:
        return MediaAuditHistoryPage(items=[], next_cursor=None, returned_count=0)
    actor_ids = {row._mapping["actor_user_id"] for row in page if row._mapping["actor_user_id"]}
    actor_labels = {
        actor_id: label
        for actor_id, label in (
            await session.execute(
                select(PublicProfile.owner_user_id, PublicProfile.display_name).where(
                    PublicProfile.owner_user_id.in_(actor_ids),
                    PublicProfile.status == "active",
                )
            )
        ).all()
    }
    page_media_ids = {
        row._mapping["media_id"] for row in page if row._mapping["media_id"] is not None
    }
    thumbnail_ids = set(
        await session.scalars(
            select(CatalogueMediaDerivative.catalogue_media_id).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(page_media_ids),
                CatalogueMediaDerivative.kind == "thumbnail",
            )
        )
    )
    items: list[MediaAuditHistoryItem] = []
    for row in page:
        mapping = row._mapping
        item = cast(CatalogueItem, row[12])
        media_identity = cast(UUID | None, mapping["media_id"])
        preview = None
        if media_identity is not None:
            preview = MediaAuditPreview(state="missing")
            if media_identity in thumbnail_ids:
                preview = MediaAuditPreview(
                    state="available",
                    url=str(
                        request.app.url_path_for(
                            "catalogue_timeline_preview",
                            catalogue_item_id=str(mapping["catalogue_item_id"]),
                            catalogue_media_id=str(media_identity),
                        )
                    ),
                )
        items.append(
            MediaAuditHistoryItem(
                event_id=mapping["event_id"],
                event_type=mapping["event_type"],
                occurred_at=mapping["occurred_at"],
                catalogue_item=_model_context(
                    item,
                    cast(str, mapping["manufacturer_name"]),
                    cast(str | None, mapping["series_name"]),
                    locale=locale,
                ),
                media_id=media_identity,
                source_kind=mapping["source_kind"],
                source_id=mapping["source_id"],
                outcome=mapping["outcome"],
                actor_label=actor_labels.get(mapping["actor_user_id"]),
                actor_relationship=cast(
                    Literal["performed_by", "authorized_by"],
                    mapping["actor_relationship"],
                ),
                legacy_review_basis=cast(
                    Literal["legacy_current_state", "legacy_unmoved_audit"] | None,
                    mapping["review_basis"],
                ),
                preview=preview,
            )
        )
    last = page[-1]._mapping
    next_cursor = None
    if has_more:
        next_cursor = _encoded_cursor(
            {
                "v": 1,
                "kind": "history",
                "filter": context_digest,
                "occurred_at": last["occurred_at"].isoformat(),
                "rank": int(last["source_rank"]),
                "event_id": last["event_id"],
            }
        )
    return MediaAuditHistoryPage(
        items=items,
        next_cursor=next_cursor,
        returned_count=len(items),
    )
