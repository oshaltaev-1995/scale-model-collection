"""Durable, exact-item Owner Quick Publish orchestration."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.auth import audit
from scale_model_collection.catalogue_content_revisions import publish_item_scope_revisions
from scale_model_collection.catalogue_media import (
    PUBLISHED_STATUS,
    RIGHTS_DECLARATION_VERSION,
    RightsDeclaration,
    approved_primary_rows,
    catalogue_media_keys,
    review_fingerprint,
    review_row,
    rights_declaration_fingerprint,
)
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    current_selections,
    item_facts_fingerprint,
    item_publication_readiness,
    latest_item_publications,
    publish_item,
    select_item_media,
    set_item_decision,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueMediaStatus,
    CatalogueSeries,
    User,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError

TERMINAL_INTENT_STATUSES = {
    "stale",
    "blocked",
    "failed",
    "verification_failed",
    "published",
}


class QuickPublishError(RuntimeError):
    def __init__(self, code: str, *, status: str = "stale") -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True, slots=True)
class QuickPublishRequestFacts:
    item_id: UUID
    owner_user_id: UUID
    idempotency_key: UUID
    filename: str
    declared_media_type: str
    view_type: str | None
    content_kind: str
    prototype_granularity: str | None
    expected_item_lock_version: int
    authorize_record_publication: bool
    rights_fingerprint: bytes


def _hash_payload(payload: dict[str, object]) -> bytes:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).digest()


def quick_publish_request_fingerprint(facts: QuickPublishRequestFacts) -> bytes:
    return _hash_payload(
        {
            "authorize_record_publication": facts.authorize_record_publication,
            "content_kind": facts.content_kind,
            "declared_media_type": facts.declared_media_type,
            "expected_item_lock_version": facts.expected_item_lock_version,
            "filename": facts.filename,
            "idempotency_key": str(facts.idempotency_key),
            "item_id": str(facts.item_id),
            "owner_user_id": str(facts.owner_user_id),
            "prototype_granularity": facts.prototype_granularity,
            "rights_fingerprint": facts.rights_fingerprint.hex(),
            "view_type": facts.view_type,
        }
    )


def upload_identity_fingerprint(media: CatalogueMedia, owner_user_id: UUID) -> bytes:
    quarantine_key, _original_key, _derivatives = catalogue_media_keys(media.id, owner_user_id)
    return _hash_payload(
        {
            "catalogue_item_id": str(media.catalogue_item_id),
            "catalogue_media_id": str(media.id),
            "declared_media_type": media.declared_media_type,
            "filename": media.original_filename,
            "owner_user_id": str(owner_user_id),
            "quarantine_storage_key": quarantine_key,
        }
    )


def quick_publish_authorization_fingerprint(
    *,
    request_fingerprint: bytes,
    item_facts: bytes,
    upload_identity: bytes,
    expected_selection_id: UUID | None,
    expected_selection_media_id: UUID | None,
    expected_selection_fingerprint: bytes | None,
    expected_publication_id: UUID | None,
    expected_publication_event_number: int | None,
) -> bytes:
    return _hash_payload(
        {
            "expected_publication_event_number": expected_publication_event_number,
            "expected_publication_id": (
                str(expected_publication_id) if expected_publication_id else None
            ),
            "expected_selection_fingerprint": (
                expected_selection_fingerprint.hex() if expected_selection_fingerprint else None
            ),
            "expected_selection_id": str(expected_selection_id) if expected_selection_id else None,
            "expected_selection_media_id": (
                str(expected_selection_media_id) if expected_selection_media_id else None
            ),
            "item_facts_fingerprint": item_facts.hex(),
            "request_fingerprint": request_fingerprint.hex(),
            "upload_identity_fingerprint": upload_identity.hex(),
        }
    )


def stored_rights_fingerprint(media: CatalogueMedia) -> bytes:
    if media.rights_basis is None:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_RIGHTS_CHANGED")
    return rights_declaration_fingerprint(
        RightsDeclaration(
            rights_basis=media.rights_basis,
            confirmed=media.rights_confirmed,
            source_url=media.source_url,
            licence_name=media.licence_name,
            licence_url=media.licence_url,
            permission_reference=media.permission_reference,
            evidence_note=media.evidence_note,
            attribution_required=media.attribution_required,
            public_attribution=media.public_attribution,
            caption=media.caption,
        )
    )


async def append_quick_publish_step(
    session: AsyncSession,
    intent: CatalogueMediaQuickPublishIntent,
    *,
    step_name: str,
    status: str,
    outcome_code: str,
    domain_resource_type: str | None = None,
    domain_resource_id: UUID | None = None,
    evidence: dict[str, object] | None = None,
) -> CatalogueMediaQuickPublishStep:
    latest_attempt = int(
        (
            await session.scalar(
                select(func.max(CatalogueMediaQuickPublishStep.attempt_number)).where(
                    CatalogueMediaQuickPublishStep.intent_id == intent.id,
                    CatalogueMediaQuickPublishStep.step_name == step_name,
                )
            )
        )
        or 0
    )
    row = CatalogueMediaQuickPublishStep(
        id=uuid4(),
        intent_id=intent.id,
        step_name=step_name,
        attempt_number=latest_attempt + 1,
        status=status,
        outcome_code=outcome_code,
        domain_resource_type=domain_resource_type,
        domain_resource_id=domain_resource_id,
        evidence_json=evidence or {},
    )
    session.add(row)
    await session.flush()
    return row


async def _step_succeeded(session: AsyncSession, intent_id: UUID, step_name: str) -> bool:
    return bool(
        await session.scalar(
            select(CatalogueMediaQuickPublishStep.id)
            .where(
                CatalogueMediaQuickPublishStep.intent_id == intent_id,
                CatalogueMediaQuickPublishStep.step_name == step_name,
                CatalogueMediaQuickPublishStep.status.in_(["succeeded", "skipped"]),
            )
            .limit(1)
        )
    )


async def _locked_intent(
    session: AsyncSession, intent_id: UUID
) -> CatalogueMediaQuickPublishIntent:
    intent = await session.scalar(
        select(CatalogueMediaQuickPublishIntent)
        .where(CatalogueMediaQuickPublishIntent.id == intent_id)
        .with_for_update()
    )
    if intent is None:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_NOT_FOUND", status="failed")
    return intent


async def _assert_owner_current(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> User:
    owner = await session.get(User, intent.owner_user_id)
    if (
        owner is None
        or owner.status != "active"
        or owner.deleted_at is not None
        or not owner.can_administer_site
    ):
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_OWNER_AUTHORITY_REVOKED")
    return owner


async def _lock_exact_item(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> CatalogueItem:
    item = await session.scalar(
        select(CatalogueItem)
        .where(CatalogueItem.id == intent.catalogue_item_id)
        .with_for_update(key_share=True)
    )
    if item is None or item.merged_into_id is not None:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
    if item.lock_version != intent.effective_item_lock_version:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
    if item_facts_fingerprint(item) != intent.expected_item_facts_fingerprint:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
    record_step_done = await _step_succeeded(session, intent.id, "record_publication")
    expected_state = (
        "published"
        if record_step_done or intent.initial_editorial_state == "published"
        else "draft"
    )
    if item.editorial_state != expected_state:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
    return item


async def _lock_exact_media(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> CatalogueMedia:
    media = await session.scalar(
        select(CatalogueMedia)
        .where(CatalogueMedia.id == intent.catalogue_media_id)
        .with_for_update()
    )
    if (
        media is None
        or media.catalogue_item_id != intent.catalogue_item_id
        or media.submitter_user_id != intent.owner_user_id
        or upload_identity_fingerprint(media, intent.owner_user_id)
        != intent.upload_identity_fingerprint
    ):
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_MEDIA_CHANGED")
    if stored_rights_fingerprint(media) != intent.rights_declaration_fingerprint:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_RIGHTS_CHANGED")
    if intent.content_sha256 is None or media.content_sha256 != intent.content_sha256:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_BYTES_CHANGED")
    if (
        intent.media_review_fingerprint is None
        or media.review_fingerprint != intent.media_review_fingerprint
        or media.review_fingerprint != review_fingerprint(media)
    ):
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_REVIEW_CHANGED")
    return media


async def _assert_publication_unchanged(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> CatalogueMediaItemPublication | None:
    latest = (await latest_item_publications(session, [intent.catalogue_item_id])).get(
        intent.catalogue_item_id
    )
    if intent.publication_id is not None:
        if latest is None or latest.id != intent.publication_id:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_PUBLICATION_CHANGED")
        return latest
    if (latest.id if latest else None) != intent.expected_publication_id or (
        latest.event_number if latest else None
    ) != intent.expected_publication_event_number:
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_PUBLICATION_CHANGED")
    return latest


async def _assert_selection_unchanged(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> CatalogueItemMediaSelection | None:
    persisted = await session.scalar(
        select(CatalogueItemMediaSelection)
        .where(
            CatalogueItemMediaSelection.catalogue_item_id == intent.catalogue_item_id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
        .with_for_update()
    )
    current = (await current_selections(session, [intent.catalogue_item_id])).get(
        intent.catalogue_item_id
    )
    if intent.selection_id is not None:
        if (
            persisted is None
            or persisted.id != intent.selection_id
            or persisted.catalogue_media_id != intent.catalogue_media_id
            or persisted.selection_fingerprint != intent.selection_fingerprint
        ):
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_SELECTION_CHANGED")
        return persisted
    if (
        (persisted.id if persisted else None) != intent.expected_selection_id
        or (current.media.id if current else None) != intent.expected_selection_media_id
        or (current.fingerprint if current else None) != intent.expected_selection_fingerprint
    ):
        raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_SELECTION_CHANGED")
    return persisted


async def _preflight(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> tuple[CatalogueItem, CatalogueMedia]:
    await _assert_owner_current(session, intent)
    item = await _lock_exact_item(session, intent)
    media = await _lock_exact_media(session, intent)
    await _assert_selection_unchanged(session, intent)
    await _assert_publication_unchanged(session, intent)
    return item, media


async def _approve(sessions: async_sessionmaker[AsyncSession], intent_id: UUID) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if await _step_succeeded(session, intent.id, "technical_approval"):
            return
        _item, media = await _preflight(session, intent)
        if media.processing_status != CatalogueMediaStatus.PENDING_REVIEW:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_MEDIA_NOT_PENDING")
        derivative_kinds = set(
            await session.scalars(
                select(CatalogueMediaDerivative.kind).where(
                    CatalogueMediaDerivative.catalogue_media_id == media.id
                )
            )
        )
        if derivative_kinds != {"thumbnail", "gallery", "detail"}:
            raise QuickPublishError(
                "CATALOGUE_QUICK_PUBLISH_DERIVATIVES_INCOMPLETE", status="blocked"
            )
        media.processing_status = CatalogueMediaStatus.APPROVED
        media.is_primary = False
        review_row(
            media,
            reviewer_user_id=intent.owner_user_id,
            reason=f"Owner Quick Publish authorization {intent.id}",
        )
        await append_quick_publish_step(
            session,
            intent,
            step_name="technical_approval",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_TECHNICALLY_APPROVED",
            domain_resource_type="catalogue_media",
            domain_resource_id=media.id,
            evidence={
                "content_sha256": media.content_sha256.hex() if media.content_sha256 else None,
                "review_fingerprint": (
                    media.review_fingerprint.hex() if media.review_fingerprint else None
                ),
                "rights_declaration_version": RIGHTS_DECLARATION_VERSION,
            },
        )
        intent.current_step = "selection"
        audit(
            session,
            action="catalogue_media.quick_publish_technical_approval",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="catalogue_media",
            resource_id=media.id,
            request_id=None,
            metadata={
                "intent_id": str(intent.id),
                "catalogue_item_id": str(intent.catalogue_item_id),
            },
        )


async def _select(sessions: async_sessionmaker[AsyncSession], intent_id: UUID) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if await _step_succeeded(session, intent.id, "selection"):
            return
        _item, media = await _preflight(session, intent)
        if media.processing_status != PUBLISHED_STATUS:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_MEDIA_NOT_APPROVED")
        try:
            selection = await select_item_media(
                session,
                item_id=intent.catalogue_item_id,
                media_id=media.id,
                selected_by_user_id=intent.owner_user_id,
            )
        except CatalogueIllustrationReviewError as exc:
            raise QuickPublishError(exc.code, status="blocked") from exc
        intent.selection_id = selection.id
        intent.selection_fingerprint = selection.selection_fingerprint
        await append_quick_publish_step(
            session,
            intent,
            step_name="selection",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_EXACT_MEDIA_SELECTED",
            domain_resource_type="catalogue_item_media_selection",
            domain_resource_id=selection.id,
            evidence={
                "catalogue_media_id": str(media.id),
                "selection_fingerprint": selection.selection_fingerprint.hex(),
            },
        )
        intent.current_step = "suitability"
        audit(
            session,
            action="catalogue_media.quick_publish_candidate_selected",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="catalogue_item_media_selection",
            resource_id=selection.id,
            request_id=None,
            metadata={
                "intent_id": str(intent.id),
                "catalogue_item_id": str(intent.catalogue_item_id),
            },
        )


async def _decide_suitability(sessions: async_sessionmaker[AsyncSession], intent_id: UUID) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if await _step_succeeded(session, intent.id, "suitability"):
            return
        _item, _media = await _preflight(session, intent)
        if not intent.authorize_suitability or intent.selection_fingerprint is None:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_AUTHORIZATION_INCOMPLETE")
        active_decision = await session.scalar(
            select(CatalogueItemMediaDecision)
            .where(
                CatalogueItemMediaDecision.catalogue_item_id == intent.catalogue_item_id,
                CatalogueItemMediaDecision.superseded_at.is_(None),
            )
            .with_for_update()
        )
        if active_decision is not None:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_SUITABILITY_CHANGED")
        try:
            decision = await set_item_decision(
                session,
                item_id=intent.catalogue_item_id,
                expected_fingerprint=intent.selection_fingerprint,
                expected_item_lock_version=intent.effective_item_lock_version,
                decision="suitable",
                comment="Owner confirmed this exact image through Quick Publish.",
                reviewer_user_id=intent.owner_user_id,
                decision_source="owner",
                source_ref=f"quick-publish:{intent.id}",
            )
        except CatalogueIllustrationReviewError as exc:
            raise QuickPublishError(exc.code) from exc
        intent.decision_id = decision.id
        await append_quick_publish_step(
            session,
            intent,
            step_name="suitability",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_SUITABILITY_RECORDED",
            domain_resource_type="catalogue_item_media_decision",
            domain_resource_id=decision.id,
            evidence={
                "decision": "suitable",
                "decision_source": "owner",
                "selection_fingerprint": decision.selection_fingerprint.hex(),
            },
        )
        intent.current_step = (
            "record_publication"
            if intent.initial_editorial_state == "draft"
            else "image_publication"
        )
        audit(
            session,
            action="catalogue_illustration.quick_publish_suitability_recorded",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="catalogue_item_media_decision",
            resource_id=decision.id,
            request_id=None,
            metadata={
                "intent_id": str(intent.id),
                "catalogue_item_id": str(intent.catalogue_item_id),
            },
        )


async def _publish_record(sessions: async_sessionmaker[AsyncSession], intent_id: UUID) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if await _step_succeeded(session, intent.id, "record_publication"):
            return
        item, _media = await _preflight(session, intent)
        if intent.initial_editorial_state == "published":
            await append_quick_publish_step(
                session,
                intent,
                step_name="record_publication",
                status="skipped",
                outcome_code="CATALOGUE_QUICK_PUBLISH_RECORD_ALREADY_PUBLISHED",
                domain_resource_type="catalogue_item",
                domain_resource_id=item.id,
            )
            intent.current_step = "image_publication"
            return
        if not intent.authorize_record_publication or item.editorial_state != "draft":
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_RECORD_AUTHORIZATION_REQUIRED")
        series = (
            await session.get(CatalogueSeries, item.series_id, with_for_update=True)
            if item.series_id
            else None
        )
        maker = await session.get(CatalogueManufacturer, item.manufacturer_id, with_for_update=True)
        if (
            maker is None
            or maker.editorial_state != "published"
            or (
                item.series_id is not None
                and (series is None or series.editorial_state != "published")
            )
        ):
            raise QuickPublishError("CATALOGUE_PARENT_NOT_PUBLISHED", status="blocked")
        item.editorial_state = "published"
        item.published_at = item.published_at or utcnow()
        item.archived_at = None
        item.lock_version += 1
        intent.effective_item_lock_version = item.lock_version
        await publish_item_scope_revisions(
            session,
            item,
            intent.owner_user_id,
        )
        await append_quick_publish_step(
            session,
            intent,
            step_name="record_publication",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_RECORD_PUBLISHED",
            domain_resource_type="catalogue_item",
            domain_resource_id=item.id,
            evidence={"lock_version": item.lock_version},
        )
        intent.current_step = "image_publication"
        audit(
            session,
            action="catalogue.authoring.catalogueitem_published",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="CatalogueItem",
            resource_id=item.id,
            request_id=None,
            metadata={
                "editorial_state": item.editorial_state,
                "intent_id": str(intent.id),
                "lock_version": item.lock_version,
            },
        )


async def _publish_image(sessions: async_sessionmaker[AsyncSession], intent_id: UUID) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if await _step_succeeded(session, intent.id, "image_publication"):
            return
        item, media = await _preflight(session, intent)
        if item.editorial_state != "published" or not intent.authorize_item_publication:
            raise QuickPublishError(
                "CATALOGUE_QUICK_PUBLISH_RECORD_NOT_PUBLISHED", status="blocked"
            )
        if intent.selection_id is None or intent.decision_id is None:
            raise QuickPublishError("CATALOGUE_QUICK_PUBLISH_AUTHORIZATION_INCOMPLETE")
        readiness = await item_publication_readiness(
            session, intent.catalogue_item_id, lock_for_publication=True
        )
        if (
            not readiness.ready
            or readiness.selection is None
            or readiness.decision is None
            or readiness.selection.media.id != media.id
            or readiness.persisted_selection is None
            or readiness.persisted_selection.id != intent.selection_id
            or readiness.decision.id != intent.decision_id
        ):
            raise QuickPublishError("CATALOGUE_ILLUSTRATION_ITEM_NOT_READY", status="blocked")
        try:
            publication = await publish_item(
                session,
                item_id=intent.catalogue_item_id,
                expected_readiness_fingerprint=readiness.publication_fingerprint,
                publisher_user_id=intent.owner_user_id,
            )
        except CatalogueIllustrationReviewError as exc:
            raise QuickPublishError(exc.code) from exc
        intent.publication_id = publication.id
        await append_quick_publish_step(
            session,
            intent,
            step_name="image_publication",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_IMAGE_CHECKPOINT_CREATED",
            domain_resource_type="catalogue_media_item_publication",
            domain_resource_id=publication.id,
            evidence={
                "catalogue_media_id": str(media.id),
                "event_number": publication.event_number,
                "readiness_fingerprint": readiness.fingerprint.hex(),
            },
        )
        intent.current_step = "public_verification"
        audit(
            session,
            action="catalogue_illustration.quick_publish_item_published",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="catalogue_media_item_publication",
            resource_id=publication.id,
            request_id=None,
            metadata={
                "intent_id": str(intent.id),
                "catalogue_item_id": str(intent.catalogue_item_id),
            },
        )


async def _verification_projection(
    session: AsyncSession, intent: CatalogueMediaQuickPublishIntent
) -> CatalogueMediaDerivative:
    await _assert_owner_current(session, intent)
    item = await _lock_exact_item(session, intent)
    await _lock_exact_media(session, intent)
    await _assert_selection_unchanged(session, intent)
    latest = await _assert_publication_unchanged(session, intent)
    if (
        item.editorial_state != "published"
        or latest is None
        or latest.id != intent.publication_id
        or latest.event_type != "published"
        or latest.catalogue_media_id != intent.catalogue_media_id
    ):
        raise QuickPublishError(
            "CATALOGUE_QUICK_PUBLISH_PUBLIC_PROJECTION_MISMATCH", status="verification_failed"
        )
    rows = await approved_primary_rows(
        session, [intent.catalogue_item_id], derivative_kind="detail"
    )
    projection = rows.get(intent.catalogue_item_id)
    if projection is None or projection[0].id != intent.catalogue_media_id:
        raise QuickPublishError(
            "CATALOGUE_QUICK_PUBLISH_PUBLIC_PROJECTION_MISMATCH", status="verification_failed"
        )
    return projection[1]


async def _verify_public(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    intent_id: UUID,
) -> None:
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        if intent.status == "published" and await _step_succeeded(
            session, intent.id, "public_verification"
        ):
            return
        derivative = await _verification_projection(session, intent)
        derivative_id = derivative.id
        derivative_key = derivative.storage_key
        derivative_size = derivative.byte_size
    try:
        await storage.create_read_grant(
            key=derivative_key, expires_seconds=settings.s3_read_grant_seconds
        )
        metadata = await storage.head(key=derivative_key)
    except StorageError:
        async with sessions.begin() as session:
            intent = await _locked_intent(session, intent_id)
            await append_quick_publish_step(
                session,
                intent,
                step_name="public_verification",
                status="retryable",
                outcome_code="CATALOGUE_QUICK_PUBLISH_DERIVATIVE_UNAVAILABLE",
                domain_resource_type="catalogue_media_derivative",
                domain_resource_id=derivative_id,
            )
        raise
    if metadata.byte_size != derivative_size:
        raise QuickPublishError(
            "CATALOGUE_QUICK_PUBLISH_DERIVATIVE_MISMATCH", status="verification_failed"
        )
    async with sessions.begin() as session:
        intent = await _locked_intent(session, intent_id)
        current_derivative = await _verification_projection(session, intent)
        if (
            current_derivative.id != derivative_id
            or current_derivative.byte_size != metadata.byte_size
        ):
            raise QuickPublishError(
                "CATALOGUE_QUICK_PUBLISH_PUBLIC_PROJECTION_MISMATCH",
                status="verification_failed",
            )
        now = utcnow()
        intent.public_derivative_id = derivative_id
        intent.verified_at = now
        intent.completed_at = now
        intent.status = "published"
        intent.current_step = "completed"
        intent.error_code = None
        await append_quick_publish_step(
            session,
            intent,
            step_name="public_verification",
            status="succeeded",
            outcome_code="CATALOGUE_QUICK_PUBLISH_PUBLIC_VERIFIED",
            domain_resource_type="catalogue_media_derivative",
            domain_resource_id=derivative_id,
            evidence={
                "byte_size": metadata.byte_size,
                "catalogue_media_id": str(intent.catalogue_media_id),
                "derivative_kind": "detail",
            },
        )
        audit(
            session,
            action="catalogue_media.quick_publish_public_verified",
            actor_user_id=intent.owner_user_id,
            target_user_id=None,
            resource_type="catalogue_media_quick_publish_intent",
            resource_id=intent.id,
            request_id=None,
            metadata={
                "catalogue_item_id": str(intent.catalogue_item_id),
                "catalogue_media_id": str(intent.catalogue_media_id),
                "publication_id": str(intent.publication_id),
            },
        )


async def mark_quick_publish_terminal(
    sessions: async_sessionmaker[AsyncSession],
    *,
    intent_id: UUID,
    status: str,
    error_code: str,
) -> None:
    async with sessions.begin() as session:
        intent = await session.scalar(
            select(CatalogueMediaQuickPublishIntent)
            .where(CatalogueMediaQuickPublishIntent.id == intent_id)
            .with_for_update()
        )
        if intent is None or intent.status == "published":
            return
        intent.status = status
        intent.error_code = error_code[:100]
        intent.completed_at = utcnow()
        await append_quick_publish_step(
            session,
            intent,
            step_name=(
                intent.current_step
                if intent.current_step
                in {
                    "processing",
                    "technical_approval",
                    "selection",
                    "suitability",
                    "record_publication",
                    "image_publication",
                    "public_verification",
                }
                else "processing"
            ),
            status="failed",
            outcome_code=error_code[:100],
        )


async def mark_quick_publish_worker_failure(
    sessions: async_sessionmaker[AsyncSession], *, intent_id: UUID, error_code: str
) -> None:
    async with sessions() as session:
        intent = await session.get(CatalogueMediaQuickPublishIntent, intent_id)
        verification_only = bool(intent and intent.publication_id is not None)
    await mark_quick_publish_terminal(
        sessions,
        intent_id=intent_id,
        status="verification_failed" if verification_only else "failed",
        error_code=error_code,
    )


async def execute_quick_publish(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    intent_id: UUID,
    verify_only: bool = False,
) -> str:
    """Resume one exact intent; every completed step is transactionally recoverable."""

    try:
        if verify_only:
            async with sessions() as session:
                intent = await session.get(CatalogueMediaQuickPublishIntent, intent_id)
                if intent is None or intent.publication_id is None:
                    raise QuickPublishError(
                        "CATALOGUE_QUICK_PUBLISH_VERIFICATION_RETRY_INVALID", status="failed"
                    )
            await _verify_public(sessions, storage, settings, intent_id)
            return "catalogue-quick-publish-verified"
        await _approve(sessions, intent_id)
        await _select(sessions, intent_id)
        await _decide_suitability(sessions, intent_id)
        await _publish_record(sessions, intent_id)
        await _publish_image(sessions, intent_id)
        await _verify_public(sessions, storage, settings, intent_id)
        return "catalogue-quick-publish-complete"
    except QuickPublishError as exc:
        await mark_quick_publish_terminal(
            sessions, intent_id=intent_id, status=exc.status, error_code=exc.code
        )
        return f"catalogue-quick-publish-{exc.status}:{exc.code}"
