"""Risk-based source-release re-audit policy for published illustrations."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    AuditEvent,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueMedia,
)

SOURCE_RELEASE_REAUDIT_ACTION = "catalogue_illustration.source_release_reaudit"


class ReauditClassification(StrEnum):
    VERIFIED = "verified"
    MINOR_NONMATERIAL_DIFFERENCE = "minor_nonmaterial_difference"
    REPLACEMENT_REQUIRED = "replacement_required"
    IDENTITY_REVIEW_REQUIRED = "identity_review_required"


class PublishedIllustrationRisk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prototype_key: str = Field(min_length=1, max_length=160)
    canonical_name: str = Field(min_length=1, max_length=300)
    specialized_body: bool = False
    emergency_or_service_vehicle: bool = False
    bus_or_coach_variant: bool = False
    military_or_special_purpose: bool = False
    experimental_vehicle: bool = False
    visually_distinct_releases_on_base_chassis: int = Field(default=1, ge=1, le=1000)

    @property
    def score(self) -> int:
        return (
            45 * self.specialized_body
            + 35 * self.emergency_or_service_vehicle
            + 30 * self.bus_or_coach_variant
            + 25 * self.military_or_special_purpose
            + 35 * self.experimental_vehicle
            + min(25, 5 * (self.visually_distinct_releases_on_base_chassis - 1))
            + min(20, max(0, len(self.canonical_name) - 30) // 5 * 5)
        )


class SourceReleaseReauditFinding(BaseModel):
    """One immutable comparison result; replacement uses the existing R4 path."""

    model_config = ConfigDict(extra="forbid")

    catalogue_media_id: UUID
    catalogue_item_id: UUID
    prototype_key: str = Field(min_length=1, max_length=160)
    classification: ReauditClassification
    publisher: str = Field(min_length=1, max_length=200)
    release_identifier: str = Field(min_length=1, max_length=100)
    exact_release_title: str = Field(min_length=1, max_length=300)
    release_page_url: str = Field(min_length=1, max_length=2048)
    release_configuration_facts: list[str] = Field(min_length=1, max_length=30)
    historical_corroboration_urls: list[str] = Field(min_length=1, max_length=20)
    comparison_notes: str = Field(min_length=1, max_length=2000)
    preserve_prior_asset: bool = True
    route: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def replacement_uses_audited_r4(self) -> SourceReleaseReauditFinding:
        if self.classification == ReauditClassification.REPLACEMENT_REQUIRED:
            if self.route != "audited-r4-replacement":
                raise ValueError("factual replacements must use the audited R4 path")
        if not self.preserve_prior_asset:
            raise ValueError("published re-audit must preserve prior assets and lineage")
        return self

    @property
    def evidence_fingerprint(self) -> str:
        payload = self.model_dump(mode="json", exclude={"route"})
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
        return hashlib.sha256(encoded).hexdigest()


def rank_published_reaudit(
    rows: list[PublishedIllustrationRisk],
) -> list[PublishedIllustrationRisk]:
    """Prioritize factual risk without implying that the full corpus needs regeneration."""

    return sorted(rows, key=lambda row: (-row.score, row.canonical_name, row.prototype_key))


async def source_release_reaudit_summary(session: AsyncSession) -> dict[str, object]:
    """Summarize the latest item-scoped findings without changing campaign state."""

    events = list(
        await session.scalars(
            select(AuditEvent)
            .where(AuditEvent.action == SOURCE_RELEASE_REAUDIT_ACTION)
            .order_by(AuditEvent.created_at, AuditEvent.id)
        )
    )
    latest_by_item: dict[str, AuditEvent] = {}
    for event in events:
        item_id = str(event.metadata_json.get("catalogue_item_id") or "")
        if item_id:
            latest_by_item[item_id] = event
    classifications = Counter(
        str(event.metadata_json.get("classification") or "unknown")
        for event in latest_by_item.values()
    )
    media_ids = {event.resource_id for event in latest_by_item.values()}
    replacement_media_ids = {
        event.resource_id
        for event in latest_by_item.values()
        if event.metadata_json.get("classification")
        == ReauditClassification.REPLACEMENT_REQUIRED.value
    }
    return {
        "schema_version": "source-release-reaudit-summary-v1",
        "audit_events_total": len(events),
        "catalogue_items_audited": len(latest_by_item),
        "published_assets_audited": len(media_ids),
        "latest_classifications": dict(sorted(classifications.items())),
        "replacement_items": classifications[ReauditClassification.REPLACEMENT_REQUIRED.value],
        "replacement_assets": len(replacement_media_ids),
    }


async def record_source_release_reaudit(
    session: AsyncSession,
    *,
    finding: SourceReleaseReauditFinding,
    actor_user_id: UUID,
    apply: bool,
) -> dict[str, object]:
    """Append one item-scoped, idempotent revalidation finding.

    The finding deliberately does not change publication or coverage state. Repairs use the
    existing audited R4 replacement path after the exact release has been resolved.
    """

    row = (
        await session.execute(
            select(CatalogueMedia, CatalogueIllustrationAttempt)
            .join(
                CatalogueIllustrationAttempt,
                CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id,
            )
            .where(CatalogueMedia.id == finding.catalogue_media_id)
        )
    ).one_or_none()
    if row is None:
        raise ValueError("catalogue media is not an illustration-factory asset")
    media, attempt = row
    if media.processing_status != "approved":
        raise ValueError("source-release revalidation requires a currently approved asset")
    plan = (
        await session.execute(
            select(CatalogueIllustrationItemPlan).where(
                CatalogueIllustrationItemPlan.catalogue_item_id == finding.catalogue_item_id,
                CatalogueIllustrationItemPlan.illustration_job_id == attempt.illustration_job_id,
                CatalogueIllustrationItemPlan.planning_status == "covered",
            )
        )
    ).scalar_one_or_none()
    if plan is None:
        raise ValueError("catalogue item is not currently covered by the audited asset")

    fingerprint = finding.evidence_fingerprint
    existing = (
        await session.execute(
            select(AuditEvent).where(
                AuditEvent.action == SOURCE_RELEASE_REAUDIT_ACTION,
                AuditEvent.resource_type == "catalogue_media",
                AuditEvent.resource_id == finding.catalogue_media_id,
                AuditEvent.metadata_json["catalogue_item_id"].astext
                == str(finding.catalogue_item_id),
                AuditEvent.metadata_json["evidence_fingerprint"].astext == fingerprint,
            )
        )
    ).scalar_one_or_none()
    result = {
        "catalogue_media_id": finding.catalogue_media_id,
        "catalogue_item_id": finding.catalogue_item_id,
        "prototype_key": finding.prototype_key,
        "classification": finding.classification,
        "evidence_fingerprint": fingerprint,
        "already_recorded": existing is not None,
        "dry_run": not apply,
    }
    if existing is not None or not apply:
        return result
    session.add(
        AuditEvent(
            actor_user_id=actor_user_id,
            target_user_id=media.submitter_user_id,
            action=SOURCE_RELEASE_REAUDIT_ACTION,
            resource_type="catalogue_media",
            resource_id=media.id,
            request_id=f"legacy-revalidation:{fingerprint[:16]}",
            metadata_json={
                "schema_version": "source-release-reaudit-v1",
                "catalogue_item_id": str(finding.catalogue_item_id),
                "prototype_key": finding.prototype_key,
                "classification": finding.classification.value,
                "publisher": finding.publisher,
                "release_identifier": finding.release_identifier,
                "exact_release_title": finding.exact_release_title,
                "release_page_url": finding.release_page_url,
                "release_configuration_facts": finding.release_configuration_facts,
                "historical_corroboration_urls": finding.historical_corroboration_urls,
                "comparison_notes": finding.comparison_notes,
                "preserve_prior_asset": finding.preserve_prior_asset,
                "route": finding.route,
                "evidence_fingerprint": fingerprint,
            },
        )
    )
    return result
