"""Bounded, append-only reconciliation for the owner-approved Saratov cohort.

This module deliberately does not call the bulk illustration planner.  Every permitted
CatalogueItem, target, candidate checksum, and predecessor media row comes from a versioned
owner manifest.  Public delivery remains controlled by the independent fail-closed cohort gate.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.catalogue_illustration_factory import (
    FACTORY_RIGHTS_VERSION,
    deterministic_id,
)
from scale_model_collection.catalogue_media import (
    catalogue_media_keys,
    process_catalogue_media,
    review_row,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationPlanningStatus,
    CatalogueIllustrationReference,
    CatalogueIllustrationStatus,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueMedia,
    CatalogueMediaContentKind,
    CatalogueMediaRightsBasis,
    CatalogueMediaStatus,
    CatalogueSource,
    User,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

RECONCILIATION_ACTION = "catalogue_illustration.saratov_owner_reconciliation"
RECONCILIATION_TEMPLATE_VERSION = "SARATOV_OWNER_RECONCILIATION_V1"


class ReconciliationRelease(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_key: str
    source_record_key: str
    catalogue_item_id: UUID
    identity: str | None = None


class ReconciliationAsset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    mode: Literal["APPEND_ONLY_REPLACEMENT", "REUSE_EXISTING_APPROVED"]
    supersedes_media_id: UUID | None = None
    media_id: UUID | None = None


class ReconciliationRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    prototype_key: str
    canonical_name: str
    classification: Literal["PROTOTYPE_REPRESENTATIVE", "RELEASE_EXACT"]
    owner_visual_approval: str
    selected_asset: ReconciliationAsset
    releases: list[ReconciliationRelease] = Field(min_length=1, max_length=2)
    explicit_exclusion: ReconciliationRelease | None = None
    public_eligible: bool


class SaratovOwnerReconciliationManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[
        "saratov-owner-approved-reconciliation-v1",
        "saratov-complete-reviewed-cohort-v1",
    ]
    decision_date: str
    publication_policy_version: Literal["complete-reviewed-series-v1"]
    publication_status: Literal[
        "internal-reconciliation-only",
        "public-cohort-authorized",
    ]
    media_semantics: dict[str, object]
    relationships: list[ReconciliationRelationship] = Field(min_length=12, max_length=52)
    cohort_readiness: dict[str, object]
    owner_decisions: list[dict[str, object]] = Field(default_factory=list)
    unresolved_legacy_mappings: list[str]
    safety: dict[str, object]


@dataclass(frozen=True)
class ReconciliationResult:
    relationships: int
    release_plans: int
    jobs_created: int
    media_staged: int
    media_approved: int
    plans_changed: int
    already_reconciled: int
    dry_run: bool


def plan_binding_matches(
    *,
    current_job_id: UUID | None,
    current_status: str,
    current_granularity: str | None,
    target_job_id: UUID,
    target_granularity: str,
) -> bool:
    """Return whether rerunning the bounded plan update is a no-op."""

    return (
        current_job_id == target_job_id
        and current_status == CatalogueIllustrationPlanningStatus.COVERED
        and current_granularity == target_granularity
    )


def load_reconciliation_manifest(path: Path) -> SaratovOwnerReconciliationManifest:
    manifest = SaratovOwnerReconciliationManifest.model_validate_json(
        path.read_text(encoding="utf-8")
    )
    keys = [row.key for row in manifest.relationships]
    item_ids = [
        release.catalogue_item_id for row in manifest.relationships for release in row.releases
    ]
    if len(set(keys)) != len(keys):
        raise ValueError("owner reconciliation contains duplicate relationship keys")
    if len(set(item_ids)) != len(item_ids):
        raise ValueError("one CatalogueItem appears in more than one owner relationship")
    if manifest.safety.get("bounded_relationship_count") != len(manifest.relationships):
        raise ValueError("owner reconciliation bound does not match the manifest")
    if manifest.safety.get("unrestricted_planner_allowed") is not False:
        raise ValueError("owner reconciliation must prohibit the unrestricted planner")
    if manifest.cohort_readiness.get("total_records") != 52:
        raise ValueError("owner reconciliation must account for all 52 Saratov records")
    if manifest.schema_version == "saratov-owner-approved-reconciliation-v1":
        if len(manifest.relationships) != 12:
            raise ValueError("cross-series reconciliation must contain exactly 12 relationships")
        if manifest.publication_status != "internal-reconciliation-only":
            raise ValueError("cross-series reconciliation must remain internal")
        if manifest.cohort_readiness.get("publication_gate") != "BLOCKED":
            raise ValueError("incomplete Saratov cohort must remain publication-blocked")
        if any(row.public_eligible for row in manifest.relationships):
            raise ValueError("cross-series reconciliation cannot activate public media")
    else:
        if len(manifest.relationships) != 52:
            raise ValueError("complete Saratov cohort must contain exactly 52 records")
        if manifest.publication_status != "public-cohort-authorized":
            raise ValueError("complete Saratov cohort must be explicitly authorized")
        if manifest.cohort_readiness.get("publication_gate") != "AUTHORIZED":
            raise ValueError("complete Saratov cohort must carry an authorized gate")
        if any(len(row.releases) != 1 for row in manifest.relationships):
            raise ValueError("complete Saratov cohort records must each target one Saratov item")
        if any(
            row.releases[0].source_key != "saratov.project-curated-workbook"
            for row in manifest.relationships
        ):
            raise ValueError("complete Saratov cohort may contain only Saratov source records")
        if not all(row.public_eligible for row in manifest.relationships):
            raise ValueError("complete Saratov cohort must authorize every pinned record")
        decisions = {
            str(row.get("source_record_key")): row.get("decision")
            for row in manifest.owner_decisions
        }
        if decisions != {
            "saratov:numbered:A7": "OWNER_VISUALLY_ACCEPTED",
            "saratov:numbered:A10": "OWNER_VISUALLY_ACCEPTED",
            "saratov:unnumbered:vaz-2109": "OWNER_VISUALLY_ACCEPTED",
        }:
            raise ValueError(
                "complete Saratov cohort must preserve the three final owner decisions"
            )
        if any(
            row.owner_visual_approval
            not in {
                "OWNER_VISUALLY_ACCEPTED_COMPLETE_COHORT",
                "OWNER_VISUALLY_ACCEPTED_2026-10-15",
            }
            for row in manifest.relationships
        ):
            raise ValueError("complete Saratov cohort requires owner visual acceptance")
    return manifest


def validate_candidate_files(
    manifest: SaratovOwnerReconciliationManifest, repository: Path
) -> None:
    for relationship in manifest.relationships:
        asset = relationship.selected_asset
        if asset.mode == "REUSE_EXISTING_APPROVED":
            if asset.media_id is None or not asset.path.startswith("production-media://"):
                raise ValueError(f"{relationship.key}: invalid existing-media reference")
            continue
        if asset.supersedes_media_id is None:
            raise ValueError(f"{relationship.key}: replacement predecessor is missing")
        path = (repository / asset.path).resolve()
        try:
            path.relative_to(repository.resolve())
        except ValueError as exc:
            raise ValueError(f"{relationship.key}: candidate escapes repository") from exc
        if not path.is_file():
            raise ValueError(f"{relationship.key}: candidate is missing")
        if hashlib.sha256(path.read_bytes()).hexdigest() != asset.sha256:
            raise ValueError(f"{relationship.key}: candidate checksum mismatch")


async def _validate_release(
    session: AsyncSession, release: ReconciliationRelease
) -> CatalogueIllustrationItemPlan:
    item = await session.get(CatalogueItem, release.catalogue_item_id)
    if item is None or item.merged_into_id is not None:
        raise ValueError(f"{release.source_record_key}: CatalogueItem identity is unavailable")
    resolved_id = await session.scalar(
        select(CatalogueItemSourceLink.catalogue_item_id)
        .join(CatalogueSource, CatalogueSource.id == CatalogueItemSourceLink.source_id)
        .where(
            CatalogueSource.source_key == release.source_key,
            CatalogueItemSourceLink.source_record_key == release.source_record_key,
        )
    )
    if resolved_id != release.catalogue_item_id:
        raise ValueError(f"{release.source_record_key}: stable source identity mismatch")
    plan = await session.scalar(
        select(CatalogueIllustrationItemPlan)
        .where(CatalogueIllustrationItemPlan.catalogue_item_id == release.catalogue_item_id)
        .with_for_update()
    )
    if plan is None:
        raise ValueError(f"{release.source_record_key}: illustration plan is missing")
    return plan


async def _selected_attempt_for_media(
    session: AsyncSession, media_id: UUID
) -> tuple[CatalogueIllustrationAttempt, CatalogueIllustrationJob, CatalogueMedia]:
    media = await session.get(CatalogueMedia, media_id)
    attempt = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.catalogue_media_id == media_id
        )
    )
    if media is None or attempt is None:
        raise ValueError(f"media {media_id} has no immutable illustration attempt")
    job = await session.get(CatalogueIllustrationJob, attempt.illustration_job_id)
    if job is None or job.selected_attempt_number != attempt.attempt_number:
        raise ValueError(f"media {media_id} is not the selected illustration attempt")
    return attempt, job, media


async def _clone_job(
    session: AsyncSession,
    *,
    relationship: ReconciliationRelationship,
    source_job: CatalogueIllustrationJob,
) -> tuple[CatalogueIllustrationJob, bool]:
    existing = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == relationship.prototype_key
        )
    )
    if existing is not None:
        return existing, False
    job = CatalogueIllustrationJob(
        id=deterministic_id("owner-reconciliation-job", relationship.prototype_key),
        prototype_key=relationship.prototype_key,
        canonical_name=relationship.canonical_name,
        normalized_identity=source_job.normalized_identity,
        identity_confidence="exact",
        target_granularity=source_job.target_granularity,
        status=CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
        manifest_version=RECONCILIATION_TEMPLATE_VERSION,
        planner_version=RECONCILIATION_TEMPLATE_VERSION,
        search_plan_json={
            **source_job.search_plan_json,
            "owner_reconciliation": {
                "relationship": relationship.key,
                "source_job_id": str(source_job.id),
                "classification": relationship.classification,
            },
        },
        discovery_diagnostics_json={
            **source_job.discovery_diagnostics_json,
            "bounded_owner_reconciliation": relationship.key,
        },
        generation_packet_json=source_job.generation_packet_json,
        batch_qa_json=source_job.batch_qa_json,
        selected_attempt_number=None,
        unresolved_reason=None,
    )
    session.add(job)
    await session.flush([job])
    references = list(
        await session.scalars(
            select(CatalogueIllustrationReference)
            .where(CatalogueIllustrationReference.illustration_job_id == source_job.id)
            .order_by(CatalogueIllustrationReference.ordinal)
        )
    )
    for source in references:
        session.add(
            CatalogueIllustrationReference(
                id=deterministic_id(
                    "owner-reconciliation-reference", f"{relationship.prototype_key}:{source.id}"
                ),
                illustration_job_id=job.id,
                ordinal=source.ordinal,
                selected=source.selected,
                source_system=source.source_system,
                source_page_url=source.source_page_url,
                original_file_url=source.original_file_url,
                retrieval_url=source.retrieval_url,
                creator=source.creator,
                licence_identifier=source.licence_identifier,
                licence_name=source.licence_name,
                licence_url=source.licence_url,
                attribution_text=source.attribution_text,
                attribution_required=source.attribution_required,
                retrieved_at=source.retrieved_at,
                reference_checksum=source.reference_checksum,
                width=source.width,
                height=source.height,
                mime_type=source.mime_type,
                reference_granularity=source.reference_granularity,
                primary_verified=source.primary_verified,
                visual_qa_json=source.visual_qa_json,
                selection_reason=source.selection_reason,
            )
        )
    return job, True


async def _target_job(
    session: AsyncSession, relationship: ReconciliationRelationship
) -> tuple[CatalogueIllustrationJob, bool]:
    asset = relationship.selected_asset
    predecessor_id = asset.media_id or asset.supersedes_media_id
    if predecessor_id is None:
        raise ValueError(f"{relationship.key}: no predecessor identity")
    existing_target = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == relationship.prototype_key
        )
    )
    if existing_target is not None and asset.mode == "APPEND_ONLY_REPLACEMENT":
        predecessor = await session.get(CatalogueMedia, predecessor_id)
        predecessor_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.catalogue_media_id == predecessor_id
            )
        )
        replacement_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.illustration_job_id == existing_target.id,
                CatalogueIllustrationAttempt.candidate_checksum == bytes.fromhex(asset.sha256),
            )
        )
        if predecessor is None or predecessor_attempt is None:
            raise ValueError(f"{relationship.key}: predecessor history is missing")
        if replacement_attempt is not None:
            return existing_target, False
    _attempt, source_job, source_media = await _selected_attempt_for_media(session, predecessor_id)
    if source_media.content_sha256 is None:
        raise ValueError(f"{relationship.key}: predecessor has no checksum")
    expected = asset.sha256 if asset.mode == "REUSE_EXISTING_APPROVED" else None
    if expected is not None and source_media.content_sha256.hex() != expected:
        raise ValueError(f"{relationship.key}: existing media checksum mismatch")
    if source_job.prototype_key == relationship.prototype_key:
        return source_job, False
    return await _clone_job(session, relationship=relationship, source_job=source_job)


async def _stage_replacement(
    session: AsyncSession,
    storage: ObjectStorage,
    *,
    relationship: ReconciliationRelationship,
    job: CatalogueIllustrationJob,
    repository: Path,
    submitter_user_id: UUID,
) -> tuple[CatalogueMedia, bool]:
    checksum = bytes.fromhex(relationship.selected_asset.sha256)
    existing = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.illustration_job_id == job.id,
            CatalogueIllustrationAttempt.candidate_checksum == checksum,
        )
    )
    if existing is not None:
        if existing.catalogue_media_id is None:
            raise ValueError(f"{relationship.key}: existing attempt has no media candidate")
        media = await session.get(CatalogueMedia, existing.catalogue_media_id)
        if media is None:
            raise ValueError(f"{relationship.key}: existing media candidate is missing")
        return media, False

    path = (repository / relationship.selected_asset.path).resolve()
    with Image.open(path) as image:
        width, height = image.size
        mime_type = Image.MIME.get(image.format or "", "image/png")
    attempt_number = (
        int(
            await session.scalar(
                select(func.max(CatalogueIllustrationAttempt.attempt_number)).where(
                    CatalogueIllustrationAttempt.illustration_job_id == job.id
                )
            )
            or 0
        )
        + 1
    )
    media_id = deterministic_id(
        "owner-reconciliation-media",
        f"{relationship.key}:{relationship.selected_asset.sha256}",
    )
    attempt_id = deterministic_id(
        "owner-reconciliation-attempt",
        f"{relationship.key}:{relationship.selected_asset.sha256}",
    )
    quarantine_key, _original, _derivatives = catalogue_media_keys(media_id, submitter_user_id)
    candidate_key = (
        f"catalogue-illustration/candidates/{job.id}/owner-{attempt_number}-"
        f"{relationship.selected_asset.sha256[:12]}.png"
    )
    await storage.put_path(key=candidate_key, path=path, content_type=mime_type)
    await storage.put_path(key=quarantine_key, path=path, content_type=mime_type)
    now = utcnow()
    media = CatalogueMedia(
        id=media_id,
        catalogue_item_id=relationship.releases[0].catalogue_item_id,
        original_target_catalogue_item_id=relationship.releases[0].catalogue_item_id,
        submitter_user_id=submitter_user_id,
        quarantine_storage_key=quarantine_key,
        original_filename=path.name,
        declared_media_type=mime_type,
        processing_status=CatalogueMediaStatus.QUARANTINED,
        media_type="general",
        content_kind=CatalogueMediaContentKind.PROTOTYPE_ILLUSTRATION,
        prototype_granularity=job.target_granularity,
        caption=f"Prototype illustration — {relationship.canonical_name}",
        rights_basis=CatalogueMediaRightsBasis.GENERATED,
        rights_declaration_version=FACTORY_RIGHTS_VERSION,
        rights_declared_at=now,
        rights_confirmed=True,
        evidence_note=(
            "Owner-approved Saratov reconciliation; append-only candidate and predecessor "
            f"identities are pinned in {relationship.key}."
        ),
        attribution_required=False,
        sort_order=0,
        is_primary=False,
        upload_expires_at=now + timedelta(days=3650),
    )
    session.add(media)
    await session.flush([media])
    session.add(
        CatalogueIllustrationAttempt(
            id=attempt_id,
            illustration_job_id=job.id,
            attempt_number=attempt_number,
            provider="owner-approved-existing-candidate",
            model="catalogue-recovery-v2-r4",
            template_version=RECONCILIATION_TEMPLATE_VERSION,
            candidate_storage_key=candidate_key,
            candidate_checksum=checksum,
            byte_size=path.stat().st_size,
            width=width,
            height=height,
            mime_type=mime_type,
            correction_instructions_json=[],
            candidate_qa_json={
                "owner_reconciliation": relationship.key,
                "classification": relationship.classification,
                "owner_visual_approval": relationship.owner_visual_approval,
                "manifest_version": RECONCILIATION_TEMPLATE_VERSION,
                "supersedes_media_id": str(relationship.selected_asset.supersedes_media_id),
                "public_eligible": relationship.public_eligible,
            },
            qa_recommendation="pass",
            catalogue_media_id=media_id,
        )
    )
    await session.flush()
    return media, True


async def reconcile_saratov_owner_approved(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    manifest: SaratovOwnerReconciliationManifest,
    repository: Path,
    submitter_user_id: UUID,
    reviewer_user_id: UUID,
    apply: bool,
) -> ReconciliationResult:
    """Validate and optionally apply only the manifest-pinned Saratov relationships."""

    if submitter_user_id == reviewer_user_id:
        raise ValueError("submitter and reviewer must be distinct")
    validate_candidate_files(manifest, repository)
    jobs_created = 0
    staged: list[tuple[UUID, UUID]] = []
    relation_jobs: dict[str, UUID] = {}
    async with sessions.begin() as session:
        if await session.get(User, submitter_user_id) is None:
            raise ValueError("submitter does not exist")
        reviewer = await session.get(User, reviewer_user_id)
        if reviewer is None or not (reviewer.is_catalogue_reviewer or reviewer.is_owner_admin):
            raise ValueError("reviewer identity is unavailable")
        for relationship in manifest.relationships:
            for release in relationship.releases:
                await _validate_release(session, release)
            if relationship.explicit_exclusion is not None:
                await _validate_release(session, relationship.explicit_exclusion)
            job, created = await _target_job(session, relationship)
            jobs_created += int(created)
            relation_jobs[relationship.key] = job.id
            if relationship.selected_asset.mode == "APPEND_ONLY_REPLACEMENT":
                if not apply:
                    continue
                media, was_staged = await _stage_replacement(
                    session,
                    storage,
                    relationship=relationship,
                    job=job,
                    repository=repository,
                    submitter_user_id=submitter_user_id,
                )
                if was_staged:
                    staged.append((media.id, submitter_user_id))
        if not apply:
            await session.rollback()

    if not apply:
        return ReconciliationResult(
            relationships=len(manifest.relationships),
            release_plans=sum(len(row.releases) for row in manifest.relationships),
            jobs_created=jobs_created,
            media_staged=0,
            media_approved=0,
            plans_changed=0,
            already_reconciled=0,
            dry_run=True,
        )

    for media_id, owner_id in staged:
        result = await process_catalogue_media(
            sessions,
            storage,
            settings,
            media_id=media_id,
            submitter_user_id=owner_id,
        )
        if result not in {
            "catalogue-media-pending-review",
            "catalogue-media-approved",
            "catalogue-media-exact-duplicate",
        }:
            raise ValueError(f"media processing failed safely for {media_id}: {result}")

    media_approved = 0
    plans_changed = 0
    already_reconciled = 0
    async with sessions.begin() as session:
        for relationship in manifest.relationships:
            target_job = await session.get(
                CatalogueIllustrationJob, relation_jobs[relationship.key]
            )
            if target_job is None:
                raise ValueError(f"{relationship.key}: target job disappeared")
            asset = relationship.selected_asset
            if asset.mode == "REUSE_EXISTING_APPROVED":
                if asset.media_id is None:
                    raise ValueError(f"{relationship.key}: existing media identity is missing")
                attempt, selected_job, media = await _selected_attempt_for_media(
                    session, asset.media_id
                )
                del attempt
                if selected_job.id != target_job.id:
                    raise ValueError(f"{relationship.key}: existing media target changed")
                selected_media = media
            else:
                candidate_attempt = await session.scalar(
                    select(CatalogueIllustrationAttempt).where(
                        CatalogueIllustrationAttempt.illustration_job_id == target_job.id,
                        CatalogueIllustrationAttempt.candidate_checksum
                        == bytes.fromhex(asset.sha256),
                    )
                )
                if candidate_attempt is None or candidate_attempt.catalogue_media_id is None:
                    raise ValueError(f"{relationship.key}: staged attempt is missing")
                candidate_media = await session.get(
                    CatalogueMedia, candidate_attempt.catalogue_media_id
                )
                if candidate_media is None:
                    raise ValueError(f"{relationship.key}: staged media is missing")
                selected_media = candidate_media
                if candidate_media.processing_status == CatalogueMediaStatus.DUPLICATE:
                    if candidate_media.duplicate_of_id is None:
                        raise ValueError(
                            f"{relationship.key}: exact duplicate has no canonical media"
                        )
                    canonical_media = await session.get(
                        CatalogueMedia, candidate_media.duplicate_of_id
                    )
                    if (
                        canonical_media is None
                        or canonical_media.catalogue_item_id
                        != relationship.releases[0].catalogue_item_id
                        or canonical_media.content_sha256 != bytes.fromhex(asset.sha256)
                    ):
                        raise ValueError(
                            f"{relationship.key}: exact duplicate canonical media mismatch"
                        )
                    selected_media = canonical_media
                if selected_media.processing_status == CatalogueMediaStatus.PENDING_REVIEW:
                    selected_media.processing_status = CatalogueMediaStatus.APPROVED
                    selected_media.is_primary = False
                    review_row(
                        selected_media,
                        reviewer_user_id=reviewer_user_id,
                        reason=(
                            f"Owner-approved {relationship.classification} decision "
                            f"{relationship.key}; eligibility follows the checksum-pinned "
                            "complete-cohort registry."
                        ),
                    )
                    media_approved += 1
                elif selected_media.processing_status != CatalogueMediaStatus.APPROVED:
                    raise ValueError(
                        f"{relationship.key}: candidate is not reviewable: "
                        f"{selected_media.processing_status}"
                    )
                target_job.selected_attempt_number = candidate_attempt.attempt_number
                target_job.status = CatalogueIllustrationStatus.PUBLISHED
                target_job.reviewer_user_id = reviewer_user_id
                target_job.reviewed_at = utcnow()
                target_job.review_reason = (
                    f"Owner-approved {relationship.classification}; "
                    f"public_eligible={relationship.public_eligible}."
                )
            relation_changed = False
            for release in relationship.releases:
                plan = await _validate_release(session, release)
                if not plan_binding_matches(
                    current_job_id=plan.illustration_job_id,
                    current_status=plan.planning_status,
                    current_granularity=plan.coverage_granularity,
                    target_job_id=target_job.id,
                    target_granularity=target_job.target_granularity,
                ):
                    plan.illustration_job_id = target_job.id
                    plan.planning_status = CatalogueIllustrationPlanningStatus.COVERED
                    plan.coverage_granularity = target_job.target_granularity
                    plan.planner_version = RECONCILIATION_TEMPLATE_VERSION
                    plan.unresolved_reason = None
                    plans_changed += 1
                    relation_changed = True
            request_id = f"{manifest.schema_version}:{relationship.key}"
            existing_audit = await session.scalar(
                select(AuditEvent.id).where(
                    AuditEvent.action == RECONCILIATION_ACTION,
                    AuditEvent.request_id == request_id,
                )
            )
            if existing_audit is None:
                session.add(
                    AuditEvent(
                        id=deterministic_id("owner-reconciliation-audit", request_id),
                        actor_user_id=reviewer_user_id,
                        action=RECONCILIATION_ACTION,
                        resource_type="catalogue_illustration_job",
                        resource_id=target_job.id,
                        request_id=request_id,
                        metadata_json={
                            "classification": relationship.classification,
                            "candidate_sha256": asset.sha256,
                            "catalogue_item_ids": [
                                str(release.catalogue_item_id) for release in relationship.releases
                            ],
                            "public_eligible": relationship.public_eligible,
                        },
                    )
                )
                relation_changed = True
            if (
                not relation_changed
                and selected_media.processing_status == CatalogueMediaStatus.APPROVED
            ):
                already_reconciled += 1

        for relationship in manifest.relationships:
            if relationship.explicit_exclusion is None:
                continue
            excluded_plan = await _validate_release(session, relationship.explicit_exclusion)
            if excluded_plan.illustration_job_id == relation_jobs[relationship.key]:
                raise ValueError(
                    f"{relationship.explicit_exclusion.source_record_key} was incorrectly "
                    f"joined to {relationship.key}"
                )

    return ReconciliationResult(
        relationships=len(manifest.relationships),
        release_plans=sum(len(row.releases) for row in manifest.relationships),
        jobs_created=jobs_created,
        media_staged=len(staged),
        media_approved=media_approved,
        plans_changed=plans_changed,
        already_reconciled=already_reconciled,
        dry_run=False,
    )
