"""Protected, bounded Catalogue provenance and activity timeline."""

from __future__ import annotations

import asyncio
import base64
import json
from datetime import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    String,
    and_,
    case,
    exists,
    func,
    literal,
    or_,
    select,
    union_all,
)
from sqlalchemy import (
    cast as sql_cast,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import aliased
from sqlalchemy.sql import Select

from scale_model_collection.api.catalogue_review_auth import ReviewerAuth
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueFactAssertion,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueItemSourceLink,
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
    CatalogueSourceRecord,
    PublicProfile,
)
from scale_model_collection.storage import StorageError

router = APIRouter(prefix="/api/v1/catalogue/review/items", tags=["catalogue-timeline"])

TimelineFamily = Literal["record", "provenance", "media", "publication", "automation", "merge"]
_FAMILIES: tuple[TimelineFamily, ...] = (
    "record",
    "provenance",
    "media",
    "publication",
    "automation",
    "merge",
)
_PREVIEW_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp"}
_SOURCE_RANKS = frozenset(
    {10, 11, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 40, 41, 42, 50, 51, 52, 53, 60}
)


class TimelineMessageParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str | None = None
    fact: str | None = None
    origin: str | None = None
    decision: str | None = None
    source: str | None = None
    action: str | None = None
    step: str | None = None
    result: str | None = None
    scope_kind: str | None = None
    scope_key: str | None = None
    role: str | None = None
    outcome: str | None = None
    review_basis: Literal["legacy_current_state", "legacy_unmoved_audit"] | None = None


class TimelineSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    id: str


class TimelineRelated(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_id: UUID | None = None
    selection_id: UUID | None = None
    decision_id: UUID | None = None
    publication_id: UUID | None = None
    intent_id: UUID | None = None
    batch_id: UUID | None = None
    merge_id: UUID | None = None
    original_catalogue_item_id: UUID | None = None
    survivor_catalogue_item_id: UUID | None = None
    duplicate_catalogue_item_id: UUID | None = None


class TimelineTechnicalDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_code: str | None = None
    action_code: str | None = None
    source_id: UUID | None = None
    source_record_id: UUID | None = None
    source_link_id: UUID | None = None
    fact_key: str | None = None
    evidence_origin: str | None = None
    evidence_status: str | None = None
    content_kind: str | None = None
    media_type: str | None = None
    rights_basis: str | None = None
    rights_complete: bool | None = None
    decision: str | None = None
    decision_source: str | None = None
    selection_source: str | None = None
    superseded: bool | None = None
    event_number: int | None = None
    policy_version: str | None = None
    scope_kind: str | None = None
    scope_key: str | None = None
    step_name: str | None = None
    step_status: str | None = None
    outcome_code: str | None = None
    ordinal: int | None = None
    result: str | None = None
    initial_editorial_state: str | None = None
    authorize_record_publication: bool | None = None
    viewed_merge_role: str | None = None
    current_status: str | None = None
    lock_version: int | None = None
    review_basis: Literal["legacy_current_state", "legacy_unmoved_audit"] | None = None


class TimelinePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["available", "missing", "unavailable"]
    url: str | None = None


class CatalogueTimelineEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    catalogue_item_id: UUID
    event_type: str
    family: TimelineFamily
    occurred_at: datetime
    message_code: str
    parameters: TimelineMessageParameters
    actor_label: str | None
    actor_relationship: Literal["performed_by", "authorized_by"] = "performed_by"
    source: TimelineSource
    related: TimelineRelated
    technical_details: TimelineTechnicalDetails
    preview: TimelinePreview | None = None


class CatalogueTimelineItemContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    editorial_state: str
    is_tombstone: bool
    survivor_item_id: UUID | None = None
    survivor_name: str | None = None


class CatalogueTimelinePage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item: CatalogueTimelineItemContext
    items: list[CatalogueTimelineEvent]
    next_cursor: str | None


def _event_id(prefix: str, row_id: Any, suffix: str = "") -> Any:
    return func.concat(prefix, sql_cast(row_id, String), suffix)


def _payload(*values: Any) -> Any:
    return func.jsonb_build_object(*values)


def _event(
    *,
    event_id: Any,
    item_id: Any,
    event_type: Any,
    family: TimelineFamily,
    occurred_at: Any,
    source_rank: int,
    actor_user_id: Any,
    source_kind: str,
    source_id: Any,
    payload: Any,
) -> Select[Any]:
    return select(
        event_id.label("event_id"),
        item_id.label("catalogue_item_id"),
        event_type.label("event_type"),
        literal(family).label("family"),
        occurred_at.label("occurred_at"),
        literal(source_rank).label("source_rank"),
        actor_user_id.label("actor_user_id"),
        literal(source_kind).label("source_kind"),
        sql_cast(source_id, String).label("source_id"),
        payload.label("payload"),
    )


def _null_actor() -> Any:
    return sql_cast(literal(None), PGUUID(as_uuid=True))


def _timeline_selects(item_id: UUID, families: tuple[TimelineFamily, ...]) -> list[Select[Any]]:
    rows: list[Select[Any]] = []

    if "record" in families:
        authoring_created = exists(
            select(AuditEvent.id).where(
                AuditEvent.resource_type == "CatalogueItem",
                AuditEvent.resource_id == CatalogueItem.id,
                AuditEvent.action == "catalogue.authoring.item_created",
            )
        )
        rows.append(
            _event(
                event_id=_event_id("catalogue_item:", CatalogueItem.id, ":created"),
                item_id=CatalogueItem.id,
                event_type=literal("record.created"),
                family="record",
                occurred_at=CatalogueItem.created_at,
                source_rank=10,
                actor_user_id=_null_actor(),
                source_kind="catalogue_item",
                source_id=CatalogueItem.id,
                payload=_payload(
                    "state_code",
                    CatalogueItem.editorial_state,
                    "lock_version",
                    CatalogueItem.lock_version,
                ),
            ).where(CatalogueItem.id == item_id, ~authoring_created)
        )
        authoring_types = {
            "catalogue.authoring.item_created": "record.authoring_created",
            "catalogue.authoring.item_updated": "record.authoring_updated",
            "catalogue.authoring.catalogueitem_published": "record.published",
            "catalogue.authoring.catalogueitem_archived": "record.archived",
            "catalogue.authoring.catalogueitem_deleted": "record.deleted",
        }
        rows.append(
            _event(
                event_id=_event_id("audit_event:", AuditEvent.id),
                item_id=literal(item_id, type_=PGUUID(as_uuid=True)),
                event_type=case(authoring_types, value=AuditEvent.action),
                family="record",
                occurred_at=AuditEvent.created_at,
                source_rank=11,
                actor_user_id=AuditEvent.actor_user_id,
                source_kind="audit_event",
                source_id=AuditEvent.id,
                payload=_payload("action_code", AuditEvent.action),
            ).where(
                AuditEvent.resource_type == "CatalogueItem",
                AuditEvent.resource_id == item_id,
                AuditEvent.action.in_(tuple(authoring_types)),
            )
        )

    if "provenance" in families:
        for suffix, event_type, occurred_at, rank in (
            (":observed", "provenance.source_observed", CatalogueSourceRecord.created_at, 20),
            (":reviewed", "provenance.source_reviewed", CatalogueSourceRecord.reviewed_at, 21),
            (":applied", "provenance.source_applied", CatalogueSourceRecord.applied_at, 22),
        ):
            rows.append(
                _event(
                    event_id=_event_id("source_record:", CatalogueSourceRecord.id, suffix),
                    item_id=CatalogueSourceRecord.target_catalogue_item_id,
                    event_type=literal(event_type),
                    family="provenance",
                    occurred_at=occurred_at,
                    source_rank=rank,
                    actor_user_id=_null_actor(),
                    source_kind="catalogue_source_record",
                    source_id=CatalogueSourceRecord.id,
                    payload=_payload(
                        "source_id",
                        CatalogueSourceRecord.source_id,
                        "source_record_id",
                        CatalogueSourceRecord.id,
                        "state_code",
                        CatalogueSourceRecord.status,
                        "action_code",
                        CatalogueSourceRecord.proposed_action,
                    ),
                ).where(
                    CatalogueSourceRecord.target_catalogue_item_id == item_id,
                    occurred_at.is_not(None),
                )
            )
        rows.append(
            _event(
                event_id=_event_id("source_link:", CatalogueItemSourceLink.id),
                item_id=CatalogueSourceRecord.target_catalogue_item_id,
                event_type=literal("provenance.source_linked"),
                family="provenance",
                occurred_at=CatalogueItemSourceLink.created_at,
                source_rank=23,
                actor_user_id=_null_actor(),
                source_kind="catalogue_item_source_link",
                source_id=CatalogueItemSourceLink.id,
                payload=_payload(
                    "source_id",
                    CatalogueItemSourceLink.source_id,
                    "source_link_id",
                    CatalogueItemSourceLink.id,
                    "source_record_id",
                    CatalogueItemSourceLink.first_seen_record_id,
                ),
            )
            .join(
                CatalogueSourceRecord,
                CatalogueSourceRecord.id == CatalogueItemSourceLink.first_seen_record_id,
            )
            .where(CatalogueSourceRecord.target_catalogue_item_id == item_id)
        )
        rows.append(
            _event(
                event_id=_event_id("fact_assertion:", CatalogueFactAssertion.id),
                item_id=CatalogueFactAssertion.original_catalogue_item_id,
                event_type=literal("provenance.fact_asserted"),
                family="provenance",
                occurred_at=CatalogueFactAssertion.created_at,
                source_rank=24,
                actor_user_id=_null_actor(),
                source_kind="catalogue_fact_assertion",
                source_id=CatalogueFactAssertion.id,
                payload=_payload(
                    "fact_key",
                    CatalogueFactAssertion.fact_key,
                    "evidence_origin",
                    CatalogueFactAssertion.evidence_origin,
                    "evidence_status",
                    CatalogueFactAssertion.evidence_status,
                    "source_record_id",
                    CatalogueFactAssertion.source_record_id,
                    "original_catalogue_item_id",
                    CatalogueFactAssertion.original_catalogue_item_id,
                ),
            ).where(CatalogueFactAssertion.original_catalogue_item_id == item_id)
        )

    if "media" in families:
        rights_complete = and_(
            CatalogueMedia.rights_basis.is_not(None),
            CatalogueMedia.rights_declared_at.is_not(None),
            CatalogueMedia.rights_declaration_version.is_not(None),
            CatalogueMedia.rights_confirmed.is_(True),
        )
        rows.append(
            _event(
                event_id=_event_id("catalogue_media:", CatalogueMedia.id, ":submitted"),
                item_id=CatalogueMedia.original_target_catalogue_item_id,
                event_type=literal("media.submitted"),
                family="media",
                occurred_at=CatalogueMedia.created_at,
                source_rank=30,
                actor_user_id=CatalogueMedia.submitter_user_id,
                source_kind="catalogue_media",
                source_id=CatalogueMedia.id,
                payload=_payload(
                    "media_id",
                    CatalogueMedia.id,
                    "original_catalogue_item_id",
                    CatalogueMedia.original_target_catalogue_item_id,
                    "content_kind",
                    CatalogueMedia.content_kind,
                    "media_type",
                    CatalogueMedia.media_type,
                    "rights_basis",
                    CatalogueMedia.rights_basis,
                    "rights_complete",
                    rights_complete,
                ),
            ).where(CatalogueMedia.original_target_catalogue_item_id == item_id)
        )
        media_audit_types = {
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
                AuditEvent.action.in_(tuple(media_audit_types)),
            )
        )
        legacy_review_precedes_merge = exists(
            select(CatalogueMerge.id).where(
                CatalogueMerge.duplicate_item_id
                == CatalogueMedia.original_target_catalogue_item_id,
                CatalogueMerge.created_at >= CatalogueMedia.reviewed_at,
            )
        )
        legacy_review_types = case(
            (CatalogueMedia.processing_status == "approved", "media.approved"),
            else_="media.rejected",
        )
        rows.append(
            _event(
                event_id=_event_id("catalogue_media:", CatalogueMedia.id, ":reviewed"),
                item_id=CatalogueMedia.original_target_catalogue_item_id,
                event_type=legacy_review_types,
                family="media",
                occurred_at=CatalogueMedia.reviewed_at,
                source_rank=31,
                actor_user_id=CatalogueMedia.reviewer_user_id,
                source_kind="catalogue_media",
                source_id=CatalogueMedia.id,
                payload=_payload(
                    "media_id",
                    CatalogueMedia.id,
                    "state_code",
                    CatalogueMedia.processing_status,
                    "review_basis",
                    "legacy_current_state",
                ),
            ).where(
                CatalogueMedia.original_target_catalogue_item_id == item_id,
                or_(
                    CatalogueMedia.catalogue_item_id == item_id,
                    legacy_review_precedes_merge,
                ),
                CatalogueMedia.reviewed_at.is_not(None),
                CatalogueMedia.processing_status.in_(("approved", "rejected")),
                ~recorded_moderation,
            )
        )
        recorded_item_id = AuditEvent.metadata_json["catalogue_item_id"].astext
        rows.append(
            _event(
                event_id=_event_id("audit_event:", AuditEvent.id),
                item_id=literal(item_id, type_=PGUUID(as_uuid=True)),
                event_type=case(media_audit_types, value=AuditEvent.action),
                family="media",
                occurred_at=AuditEvent.created_at,
                source_rank=32,
                actor_user_id=AuditEvent.actor_user_id,
                source_kind="audit_event",
                source_id=AuditEvent.id,
                payload=_payload(
                    "media_id",
                    CatalogueMedia.id,
                    "action_code",
                    AuditEvent.action,
                ),
            )
            .join(CatalogueMedia, CatalogueMedia.id == AuditEvent.resource_id)
            .where(
                recorded_item_id == str(item_id),
                AuditEvent.resource_type == "catalogue_media",
                AuditEvent.action.in_(tuple(media_audit_types)),
            )
        )
        rows.append(
            _event(
                event_id=_event_id("audit_event:", AuditEvent.id),
                item_id=CatalogueMedia.catalogue_item_id,
                event_type=case(media_audit_types, value=AuditEvent.action),
                family="media",
                occurred_at=AuditEvent.created_at,
                source_rank=32,
                actor_user_id=AuditEvent.actor_user_id,
                source_kind="audit_event",
                source_id=AuditEvent.id,
                payload=_payload(
                    "media_id",
                    CatalogueMedia.id,
                    "action_code",
                    AuditEvent.action,
                    "review_basis",
                    "legacy_unmoved_audit",
                ),
            )
            .join(CatalogueMedia, CatalogueMedia.id == AuditEvent.resource_id)
            .where(
                CatalogueMedia.catalogue_item_id == item_id,
                CatalogueMedia.original_target_catalogue_item_id == item_id,
                recorded_item_id.is_(None),
                AuditEvent.resource_type == "catalogue_media",
                AuditEvent.action.in_(tuple(media_audit_types)),
            )
        )
        rows.append(
            _event(
                event_id=_event_id("media_selection:", CatalogueItemMediaSelection.id),
                item_id=CatalogueItemMediaSelection.catalogue_item_id,
                event_type=literal("media.selected"),
                family="media",
                occurred_at=CatalogueItemMediaSelection.created_at,
                source_rank=33,
                actor_user_id=CatalogueItemMediaSelection.selected_by_user_id,
                source_kind="catalogue_item_media_selection",
                source_id=CatalogueItemMediaSelection.id,
                payload=_payload(
                    "media_id",
                    CatalogueItemMediaSelection.catalogue_media_id,
                    "selection_id",
                    CatalogueItemMediaSelection.id,
                    "selection_source",
                    CatalogueItemMediaSelection.source,
                    "superseded",
                    CatalogueItemMediaSelection.superseded_at.is_not(None),
                ),
            ).where(CatalogueItemMediaSelection.catalogue_item_id == item_id)
        )
        rows.append(
            _event(
                event_id=_event_id("media_decision:", CatalogueItemMediaDecision.id),
                item_id=CatalogueItemMediaDecision.catalogue_item_id,
                event_type=literal("media.suitability_recorded"),
                family="media",
                occurred_at=CatalogueItemMediaDecision.created_at,
                source_rank=34,
                actor_user_id=CatalogueItemMediaDecision.reviewer_user_id,
                source_kind="catalogue_item_media_decision",
                source_id=CatalogueItemMediaDecision.id,
                payload=_payload(
                    "media_id",
                    CatalogueItemMediaDecision.catalogue_media_id,
                    "decision_id",
                    CatalogueItemMediaDecision.id,
                    "decision",
                    CatalogueItemMediaDecision.decision,
                    "decision_source",
                    CatalogueItemMediaDecision.decision_source,
                    "superseded",
                    CatalogueItemMediaDecision.superseded_at.is_not(None),
                ),
            ).where(CatalogueItemMediaDecision.catalogue_item_id == item_id)
        )

    if "publication" in families:
        rows.append(
            _event(
                event_id=_event_id("item_publication:", CatalogueMediaItemPublication.id),
                item_id=CatalogueMediaItemPublication.catalogue_item_id,
                event_type=case(
                    (
                        CatalogueMediaItemPublication.event_type == "published",
                        "publication.item_published",
                    ),
                    else_="publication.item_revoked",
                ),
                family="publication",
                occurred_at=CatalogueMediaItemPublication.created_at,
                source_rank=40,
                actor_user_id=CatalogueMediaItemPublication.actor_user_id,
                source_kind="catalogue_media_item_publication",
                source_id=CatalogueMediaItemPublication.id,
                payload=_payload(
                    "publication_id",
                    CatalogueMediaItemPublication.id,
                    "media_id",
                    CatalogueMediaItemPublication.catalogue_media_id,
                    "selection_id",
                    CatalogueMediaItemPublication.selection_id,
                    "decision_id",
                    CatalogueMediaItemPublication.decision_id,
                    "event_number",
                    CatalogueMediaItemPublication.event_number,
                    "state_code",
                    CatalogueMediaItemPublication.event_type,
                    "policy_version",
                    CatalogueMediaItemPublication.policy_version,
                ),
            ).where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
        )
        cohort_join = CatalogueMediaCohortPublicationItem.__table__.join(
            CatalogueMediaCohortPublication,
            CatalogueMediaCohortPublication.id
            == CatalogueMediaCohortPublicationItem.publication_id,
        )
        rows.append(
            _event(
                event_id=_event_id(
                    "cohort_publication:", CatalogueMediaCohortPublication.id, ":published"
                ),
                item_id=CatalogueMediaCohortPublicationItem.catalogue_item_id,
                event_type=literal("publication.cohort_published"),
                family="publication",
                occurred_at=CatalogueMediaCohortPublication.published_at,
                source_rank=41,
                actor_user_id=CatalogueMediaCohortPublication.published_by_user_id,
                source_kind="catalogue_media_cohort_publication",
                source_id=CatalogueMediaCohortPublication.id,
                payload=_payload(
                    "publication_id",
                    CatalogueMediaCohortPublication.id,
                    "media_id",
                    CatalogueMediaCohortPublicationItem.catalogue_media_id,
                    "selection_id",
                    CatalogueMediaCohortPublicationItem.selection_id,
                    "decision_id",
                    CatalogueMediaCohortPublicationItem.decision_id,
                    "scope_kind",
                    CatalogueMediaCohortPublication.scope_kind,
                    "scope_key",
                    CatalogueMediaCohortPublication.scope_key,
                    "policy_version",
                    CatalogueMediaCohortPublication.policy_version,
                ),
            )
            .select_from(cohort_join)
            .where(CatalogueMediaCohortPublicationItem.catalogue_item_id == item_id)
        )
        rows.append(
            _event(
                event_id=_event_id(
                    "cohort_publication:", CatalogueMediaCohortPublication.id, ":revoked"
                ),
                item_id=CatalogueMediaCohortPublicationItem.catalogue_item_id,
                event_type=literal("publication.cohort_revoked"),
                family="publication",
                occurred_at=CatalogueMediaCohortPublication.revoked_at,
                source_rank=42,
                actor_user_id=CatalogueMediaCohortPublication.revoked_by_user_id,
                source_kind="catalogue_media_cohort_publication",
                source_id=CatalogueMediaCohortPublication.id,
                payload=_payload(
                    "publication_id",
                    CatalogueMediaCohortPublication.id,
                    "media_id",
                    CatalogueMediaCohortPublicationItem.catalogue_media_id,
                    "scope_kind",
                    CatalogueMediaCohortPublication.scope_kind,
                    "scope_key",
                    CatalogueMediaCohortPublication.scope_key,
                    "policy_version",
                    CatalogueMediaCohortPublication.policy_version,
                ),
            )
            .select_from(cohort_join)
            .where(
                CatalogueMediaCohortPublicationItem.catalogue_item_id == item_id,
                CatalogueMediaCohortPublication.revoked_at.is_not(None),
            )
        )

    if "automation" in families:
        rows.append(
            _event(
                event_id=_event_id("quick_publish_intent:", CatalogueMediaQuickPublishIntent.id),
                item_id=CatalogueMediaQuickPublishIntent.catalogue_item_id,
                event_type=literal("automation.quick_authorized"),
                family="automation",
                occurred_at=CatalogueMediaQuickPublishIntent.created_at,
                source_rank=50,
                actor_user_id=CatalogueMediaQuickPublishIntent.owner_user_id,
                source_kind="catalogue_media_quick_publish_intent",
                source_id=CatalogueMediaQuickPublishIntent.id,
                payload=_payload(
                    "intent_id",
                    CatalogueMediaQuickPublishIntent.id,
                    "media_id",
                    CatalogueMediaQuickPublishIntent.catalogue_media_id,
                    "initial_editorial_state",
                    CatalogueMediaQuickPublishIntent.initial_editorial_state,
                    "authorize_record_publication",
                    CatalogueMediaQuickPublishIntent.authorize_record_publication,
                    "current_status",
                    CatalogueMediaQuickPublishIntent.status,
                ),
            ).where(CatalogueMediaQuickPublishIntent.catalogue_item_id == item_id)
        )
        rows.append(
            _event(
                event_id=_event_id("quick_publish_step:", CatalogueMediaQuickPublishStep.id),
                item_id=CatalogueMediaQuickPublishIntent.catalogue_item_id,
                event_type=literal("automation.quick_step"),
                family="automation",
                occurred_at=CatalogueMediaQuickPublishStep.created_at,
                source_rank=51,
                actor_user_id=CatalogueMediaQuickPublishIntent.owner_user_id,
                source_kind="catalogue_media_quick_publish_step",
                source_id=CatalogueMediaQuickPublishStep.id,
                payload=_payload(
                    "intent_id",
                    CatalogueMediaQuickPublishIntent.id,
                    "media_id",
                    CatalogueMediaQuickPublishIntent.catalogue_media_id,
                    "step_name",
                    CatalogueMediaQuickPublishStep.step_name,
                    "step_status",
                    CatalogueMediaQuickPublishStep.status,
                    "outcome_code",
                    CatalogueMediaQuickPublishStep.outcome_code,
                    "actor_relationship",
                    "authorized_by",
                ),
            )
            .join(
                CatalogueMediaQuickPublishIntent,
                CatalogueMediaQuickPublishIntent.id == CatalogueMediaQuickPublishStep.intent_id,
            )
            .where(CatalogueMediaQuickPublishIntent.catalogue_item_id == item_id)
        )
        batch_join = CatalogueMediaBatchPublicationItem.__table__.join(
            CatalogueMediaBatchPublication,
            CatalogueMediaBatchPublication.id == CatalogueMediaBatchPublicationItem.batch_id,
        )
        rows.append(
            _event(
                event_id=_event_id(
                    "batch_publication_item:",
                    CatalogueMediaBatchPublicationItem.id,
                    ":authorized",
                ),
                item_id=CatalogueMediaBatchPublicationItem.catalogue_item_id,
                event_type=literal("automation.batch_authorized"),
                family="automation",
                occurred_at=CatalogueMediaBatchPublication.created_at,
                source_rank=52,
                actor_user_id=CatalogueMediaBatchPublication.owner_user_id,
                source_kind="catalogue_media_batch_publication_item",
                source_id=CatalogueMediaBatchPublicationItem.id,
                payload=_payload(
                    "batch_id",
                    CatalogueMediaBatchPublication.id,
                    "media_id",
                    CatalogueMediaBatchPublicationItem.catalogue_media_id,
                    "ordinal",
                    CatalogueMediaBatchPublicationItem.ordinal,
                    "current_status",
                    CatalogueMediaBatchPublication.status,
                ),
            )
            .select_from(batch_join)
            .where(CatalogueMediaBatchPublicationItem.catalogue_item_id == item_id)
        )
        rows.append(
            _event(
                event_id=_event_id(
                    "batch_publication_item:",
                    CatalogueMediaBatchPublicationItem.id,
                    ":result",
                ),
                item_id=CatalogueMediaBatchPublicationItem.catalogue_item_id,
                event_type=literal("automation.batch_result"),
                family="automation",
                occurred_at=CatalogueMediaBatchPublicationItem.completed_at,
                source_rank=53,
                actor_user_id=CatalogueMediaBatchPublication.owner_user_id,
                source_kind="catalogue_media_batch_publication_item",
                source_id=CatalogueMediaBatchPublicationItem.id,
                payload=_payload(
                    "batch_id",
                    CatalogueMediaBatchPublication.id,
                    "media_id",
                    CatalogueMediaBatchPublicationItem.catalogue_media_id,
                    "publication_id",
                    CatalogueMediaBatchPublicationItem.publication_id,
                    "ordinal",
                    CatalogueMediaBatchPublicationItem.ordinal,
                    "result",
                    CatalogueMediaBatchPublicationItem.result,
                    "outcome_code",
                    CatalogueMediaBatchPublicationItem.outcome_code,
                    "actor_relationship",
                    "authorized_by",
                ),
            )
            .select_from(batch_join)
            .where(
                CatalogueMediaBatchPublicationItem.catalogue_item_id == item_id,
                CatalogueMediaBatchPublicationItem.completed_at.is_not(None),
            )
        )

    if "merge" in families:
        viewed_role = case(
            (CatalogueMerge.duplicate_item_id == item_id, "original_duplicate"),
            else_="survivor",
        )
        rows.append(
            _event(
                event_id=_event_id("catalogue_merge:", CatalogueMerge.id),
                item_id=literal(item_id, type_=PGUUID(as_uuid=True)),
                event_type=literal("merge.completed"),
                family="merge",
                occurred_at=CatalogueMerge.created_at,
                source_rank=60,
                actor_user_id=CatalogueMerge.reviewer_user_id,
                source_kind="catalogue_merge",
                source_id=CatalogueMerge.id,
                payload=_payload(
                    "merge_id",
                    CatalogueMerge.id,
                    "survivor_catalogue_item_id",
                    CatalogueMerge.survivor_item_id,
                    "duplicate_catalogue_item_id",
                    CatalogueMerge.duplicate_item_id,
                    "viewed_merge_role",
                    viewed_role,
                ),
            ).where(
                or_(
                    CatalogueMerge.duplicate_item_id == item_id,
                    CatalogueMerge.survivor_item_id == item_id,
                )
            )
        )
    return rows


def _cursor(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(
    value: str, *, item_id: UUID, families: tuple[TimelineFamily, ...]
) -> tuple[datetime, int, str]:
    try:
        padding = "=" * (-len(value) % 4)
        payload = json.loads(base64.urlsafe_b64decode(value + padding))
        if not isinstance(payload, dict):
            raise ValueError
        if type(payload.get("v")) is not int or payload.get("v") != 1:
            raise ValueError
        if type(payload.get("item")) is not str or payload.get("item") != str(item_id):
            raise ValueError
        if payload.get("families") != list(families):
            raise ValueError
        if type(payload.get("occurred_at")) is not str:
            raise ValueError
        occurred_at = datetime.fromisoformat(payload["occurred_at"])
        if occurred_at.tzinfo is None:
            raise ValueError
        source_rank = payload.get("source_rank")
        if type(source_rank) is not int or source_rank not in _SOURCE_RANKS:
            raise ValueError
        event_id = payload.get("event_id")
        if type(event_id) is not str:
            raise ValueError
        if not event_id or len(event_id) > 200:
            raise ValueError
        return occurred_at, source_rank, event_id
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise auth_error(
            "CATALOGUE_TIMELINE_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from exc


def _safe_uuid(value: object) -> UUID | None:
    if value in (None, ""):
        return None
    try:
        return UUID(str(value))
    except TypeError, ValueError:
        return None


def _parameters(payload: dict[str, object]) -> TimelineMessageParameters:
    return TimelineMessageParameters(
        state=cast(str | None, payload.get("state_code") or payload.get("current_status")),
        fact=cast(str | None, payload.get("fact_key")),
        origin=cast(str | None, payload.get("evidence_origin")),
        decision=cast(str | None, payload.get("decision")),
        source=cast(str | None, payload.get("selection_source")),
        action=cast(str | None, payload.get("action_code")),
        step=cast(str | None, payload.get("step_name")),
        result=cast(str | None, payload.get("result") or payload.get("step_status")),
        scope_kind=cast(str | None, payload.get("scope_kind")),
        scope_key=cast(str | None, payload.get("scope_key")),
        role=cast(str | None, payload.get("viewed_merge_role")),
        outcome=cast(
            str | None,
            payload.get("outcome_code")
            or payload.get("result")
            or payload.get("step_status")
            or payload.get("decision"),
        ),
        review_basis=cast(
            Literal["legacy_current_state", "legacy_unmoved_audit"] | None,
            payload.get("review_basis"),
        ),
    )


def _related(payload: dict[str, object]) -> TimelineRelated:
    return TimelineRelated(
        media_id=_safe_uuid(payload.get("media_id")),
        selection_id=_safe_uuid(payload.get("selection_id")),
        decision_id=_safe_uuid(payload.get("decision_id")),
        publication_id=_safe_uuid(payload.get("publication_id")),
        intent_id=_safe_uuid(payload.get("intent_id")),
        batch_id=_safe_uuid(payload.get("batch_id")),
        merge_id=_safe_uuid(payload.get("merge_id")),
        original_catalogue_item_id=_safe_uuid(payload.get("original_catalogue_item_id")),
        survivor_catalogue_item_id=_safe_uuid(payload.get("survivor_catalogue_item_id")),
        duplicate_catalogue_item_id=_safe_uuid(payload.get("duplicate_catalogue_item_id")),
    )


def _technical(payload: dict[str, object]) -> TimelineTechnicalDetails:
    text_fields = {
        key: cast(str | None, payload.get(key))
        for key in (
            "state_code",
            "action_code",
            "fact_key",
            "evidence_origin",
            "evidence_status",
            "content_kind",
            "media_type",
            "rights_basis",
            "decision",
            "decision_source",
            "selection_source",
            "policy_version",
            "scope_kind",
            "scope_key",
            "step_name",
            "step_status",
            "outcome_code",
            "result",
            "initial_editorial_state",
            "viewed_merge_role",
            "current_status",
            "review_basis",
        )
    }
    return TimelineTechnicalDetails(
        **text_fields,
        source_id=_safe_uuid(payload.get("source_id")),
        source_record_id=_safe_uuid(payload.get("source_record_id")),
        source_link_id=_safe_uuid(payload.get("source_link_id")),
        rights_complete=cast(bool | None, payload.get("rights_complete")),
        superseded=cast(bool | None, payload.get("superseded")),
        event_number=cast(int | None, payload.get("event_number")),
        ordinal=cast(int | None, payload.get("ordinal")),
        authorize_record_publication=cast(bool | None, payload.get("authorize_record_publication")),
        lock_version=cast(int | None, payload.get("lock_version")),
    )


async def _actor_labels(session: DBSession, actor_ids: set[UUID]) -> dict[UUID, str]:
    if not actor_ids:
        return {}
    return {
        user_id: display_name
        for user_id, display_name in (
            await session.execute(
                select(PublicProfile.owner_user_id, PublicProfile.display_name).where(
                    PublicProfile.owner_user_id.in_(actor_ids),
                    PublicProfile.status == "active",
                )
            )
        ).all()
    }


def _historical_media_relationship(catalogue_item_id: UUID) -> Any:
    """Require a recorded, item-scoped relationship to the correlated media row."""

    return or_(
        CatalogueMedia.catalogue_item_id == catalogue_item_id,
        CatalogueMedia.original_target_catalogue_item_id == catalogue_item_id,
        exists(
            select(CatalogueItemMediaSelection.id).where(
                CatalogueItemMediaSelection.catalogue_item_id == catalogue_item_id,
                CatalogueItemMediaSelection.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(CatalogueItemMediaDecision.id).where(
                CatalogueItemMediaDecision.catalogue_item_id == catalogue_item_id,
                CatalogueItemMediaDecision.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(CatalogueMediaItemPublication.id).where(
                CatalogueMediaItemPublication.catalogue_item_id == catalogue_item_id,
                CatalogueMediaItemPublication.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(CatalogueMediaCohortPublicationItem.publication_id).where(
                CatalogueMediaCohortPublicationItem.catalogue_item_id == catalogue_item_id,
                CatalogueMediaCohortPublicationItem.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(CatalogueMediaQuickPublishIntent.id).where(
                CatalogueMediaQuickPublishIntent.catalogue_item_id == catalogue_item_id,
                CatalogueMediaQuickPublishIntent.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(CatalogueMediaBatchPublicationItem.id).where(
                CatalogueMediaBatchPublicationItem.catalogue_item_id == catalogue_item_id,
                CatalogueMediaBatchPublicationItem.catalogue_media_id == CatalogueMedia.id,
            )
        ),
        exists(
            select(AuditEvent.id).where(
                AuditEvent.resource_type == "catalogue_media",
                AuditEvent.resource_id == CatalogueMedia.id,
                AuditEvent.metadata_json["catalogue_item_id"].astext == str(catalogue_item_id),
            )
        ),
    )


async def _previews(
    request: Request,
    catalogue_item_id: UUID,
    session: DBSession,
    media_ids: set[UUID],
) -> dict[UUID, TimelinePreview]:
    if not media_ids:
        return {}
    derivatives = (
        await session.execute(
            select(
                CatalogueMediaDerivative.catalogue_media_id,
                CatalogueMediaDerivative.storage_key,
                CatalogueMediaDerivative.media_type,
            )
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueMediaDerivative.catalogue_media_id,
            )
            .where(
                CatalogueMediaDerivative.catalogue_media_id.in_(media_ids),
                CatalogueMediaDerivative.kind == "thumbnail",
                _historical_media_relationship(catalogue_item_id),
            )
        )
    ).all()
    result = {media_id: TimelinePreview(state="missing") for media_id in media_ids}
    if not derivatives:
        return result
    storage = request.app.state.storage
    readable = [
        (media_id, storage_key)
        for media_id, storage_key, media_type in derivatives
        if media_type in _PREVIEW_MEDIA_TYPES
    ]
    availability = await asyncio.gather(
        *(storage.head(key=storage_key) for _media_id, storage_key in readable),
        return_exceptions=True,
    )
    for (media_id, _storage_key), metadata in zip(readable, availability, strict=True):
        if isinstance(metadata, asyncio.CancelledError):
            raise metadata
        if isinstance(metadata, BaseException):
            result[media_id] = TimelinePreview(state="unavailable")
        else:
            result[media_id] = TimelinePreview(
                state="available",
                url=str(
                    request.app.url_path_for(
                        "catalogue_timeline_preview",
                        catalogue_item_id=str(catalogue_item_id),
                        catalogue_media_id=str(media_id),
                    )
                ),
            )
    return result


@router.get(
    "/{catalogue_item_id}/timeline/previews/{catalogue_media_id}",
    name="catalogue_timeline_preview",
)
async def catalogue_timeline_preview(
    catalogue_item_id: UUID,
    catalogue_media_id: UUID,
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
) -> Response:
    del auth
    derivative = (
        await session.execute(
            select(
                CatalogueMediaDerivative.storage_key,
                CatalogueMediaDerivative.media_type,
            )
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueMediaDerivative.catalogue_media_id,
            )
            .where(
                CatalogueMedia.id == catalogue_media_id,
                _historical_media_relationship(catalogue_item_id),
                CatalogueMediaDerivative.kind == "thumbnail",
            )
        )
    ).one_or_none()
    if derivative is None:
        raise auth_error("CATALOGUE_TIMELINE_PREVIEW_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    storage_key, media_type = derivative
    if media_type not in _PREVIEW_MEDIA_TYPES:
        raise auth_error("CATALOGUE_TIMELINE_PREVIEW_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    try:
        body = await request.app.state.storage.get(key=storage_key)
    except StorageError as exc:
        raise auth_error(
            "CATALOGUE_TIMELINE_PREVIEW_UNAVAILABLE",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return Response(
        content=body,
        media_type=media_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{catalogue_item_id}/timeline", response_model=CatalogueTimelinePage)
async def catalogue_item_timeline(
    catalogue_item_id: UUID,
    request: Request,
    auth: ReviewerAuth,
    session: DBSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    cursor: Annotated[str | None, Query(max_length=2048)] = None,
    family: Annotated[list[TimelineFamily] | None, Query()] = None,
) -> CatalogueTimelinePage:
    requested_families = tuple(
        candidate for candidate in _FAMILIES if family is None or candidate in set(family)
    )
    if not requested_families:
        raise auth_error(
            "CATALOGUE_TIMELINE_FAMILY_REQUIRED", status.HTTP_422_UNPROCESSABLE_CONTENT
        )

    survivor = aliased(CatalogueItem)
    context_row = (
        await session.execute(
            select(CatalogueItem, survivor)
            .outerjoin(survivor, survivor.id == CatalogueItem.merged_into_id)
            .where(CatalogueItem.id == catalogue_item_id)
        )
    ).one_or_none()
    if context_row is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    item, survivor_item = context_row
    locale = requested_locale(request, auth.user.preferred_locale)
    item_context = CatalogueTimelineItemContext(
        id=item.id,
        name=catalogue_item_display_name(item, locale),
        editorial_state=item.editorial_state,
        is_tombstone=item.merged_into_id is not None,
        survivor_item_id=item.merged_into_id,
        survivor_name=(
            catalogue_item_display_name(survivor_item, locale)
            if survivor_item is not None
            else None
        ),
    )

    sources = _timeline_selects(catalogue_item_id, requested_families)
    timeline = union_all(*sources).subquery("catalogue_timeline")
    statement = select(timeline)
    if cursor:
        occurred_at, source_rank, event_id = _decode_cursor(
            cursor,
            item_id=catalogue_item_id,
            families=requested_families,
        )
        statement = statement.where(
            or_(
                timeline.c.occurred_at < occurred_at,
                and_(
                    timeline.c.occurred_at == occurred_at,
                    timeline.c.source_rank < source_rank,
                ),
                and_(
                    timeline.c.occurred_at == occurred_at,
                    timeline.c.source_rank == source_rank,
                    timeline.c.event_id < event_id,
                ),
            )
        )
    statement = statement.order_by(
        timeline.c.occurred_at.desc(),
        timeline.c.source_rank.desc(),
        timeline.c.event_id.desc(),
    ).limit(limit + 1)
    raw_rows = (await session.execute(statement)).all()
    has_more = len(raw_rows) > limit
    raw_rows = raw_rows[:limit]

    actor_ids = {cast(UUID, row.actor_user_id) for row in raw_rows if row.actor_user_id is not None}
    payloads = [cast(dict[str, object], row.payload) for row in raw_rows]
    media_ids = {
        media_id
        for payload in payloads
        if (media_id := _safe_uuid(payload.get("media_id"))) is not None
    }
    labels, previews = await asyncio.gather(
        _actor_labels(session, actor_ids),
        _previews(request, catalogue_item_id, session, media_ids),
    )

    events: list[CatalogueTimelineEvent] = []
    for row, payload in zip(raw_rows, payloads, strict=True):
        related = _related(payload)
        events.append(
            CatalogueTimelineEvent(
                event_id=str(row.event_id),
                catalogue_item_id=row.catalogue_item_id,
                event_type=str(row.event_type),
                family=cast(TimelineFamily, row.family),
                occurred_at=row.occurred_at,
                message_code=f"catalogue.timeline.{row.event_type}",
                parameters=_parameters(payload),
                actor_label=labels.get(row.actor_user_id),
                actor_relationship=cast(
                    Literal["performed_by", "authorized_by"],
                    payload.get("actor_relationship") or "performed_by",
                ),
                source=TimelineSource(kind=str(row.source_kind), id=str(row.source_id)),
                related=related,
                technical_details=_technical(payload),
                preview=previews.get(related.media_id) if related.media_id else None,
            )
        )

    next_cursor = None
    if has_more and raw_rows:
        last = raw_rows[-1]
        next_cursor = _cursor(
            {
                "v": 1,
                "item": str(catalogue_item_id),
                "families": list(requested_families),
                "occurred_at": last.occurred_at.isoformat(),
                "source_rank": int(last.source_rank),
                "event_id": str(last.event_id),
            }
        )
    return CatalogueTimelinePage(item=item_context, items=events, next_cursor=next_cursor)
