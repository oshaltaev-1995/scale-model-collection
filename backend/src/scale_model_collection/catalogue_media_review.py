"""Item-centric Catalogue illustration review and complete-cohort publication policy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_display_images import display_derivative
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    PUBLISHED_STATUS,
    review_fingerprint,
)
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationStatus,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow

ITEM_PUBLICATION_POLICY_VERSION = "catalogue-media-item-v1"


class CatalogueIllustrationReviewError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class IllustrationSelection:
    item_id: UUID
    media: CatalogueMedia
    attempt_id: UUID | None
    fingerprint: bytes


@dataclass(frozen=True, slots=True)
class CohortReadiness:
    scope_kind: str
    scope_key: str
    item_ids: tuple[UUID, ...]
    ready_count: int
    missing_count: int
    requires_review_count: int
    replacement_required_count: int
    fingerprint: bytes

    @property
    def ready(self) -> bool:
        return bool(self.item_ids) and self.ready_count == len(self.item_ids)


@dataclass(frozen=True, slots=True)
class ItemPublicationReadiness:
    item: CatalogueItem
    selection: IllustrationSelection | None
    decision: CatalogueItemMediaDecision | None
    persisted_selection: CatalogueItemMediaSelection | None
    blockers: tuple[str, ...]
    media_review_fingerprint: bytes | None
    canonical_review_fingerprint: bytes | None
    derivative_manifest_fingerprint: bytes | None
    item_facts_fingerprint: bytes
    fingerprint: bytes
    publication_fingerprint: bytes
    latest_publication: CatalogueMediaItemPublication | None

    @property
    def ready(self) -> bool:
        return not self.blockers


def selection_fingerprint(
    *, item_id: UUID, media_id: UUID, attempt_id: UUID | None, content_sha256: bytes
) -> bytes:
    payload = {
        "attempt_id": str(attempt_id) if attempt_id else None,
        "content_sha256": content_sha256.hex(),
        "item_id": str(item_id),
        "media_id": str(media_id),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


def item_facts_fingerprint(item: CatalogueItem) -> bytes:
    """Fingerprint image-significant Catalogue facts without coupling to UI lock versions."""

    payload = {
        "article_number": item.article_number,
        "brand_id": str(item.brand_id) if item.brand_id else None,
        "colour_name": item.colour_name,
        "display_name_en": item.display_name_en,
        "display_name_ru": item.display_name_ru,
        "issue_number": item.issue_number,
        "manufacturer_id": str(item.manufacturer_id),
        "name": item.name,
        "prototype_model": item.prototype_model,
        "release_date": item.release_date.isoformat() if item.release_date else None,
        "scale_id": str(item.scale_id) if item.scale_id else None,
        "series_id": str(item.series_id) if item.series_id else None,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


def _publication_rights_complete(media: CatalogueMedia) -> bool:
    if (
        not media.rights_confirmed
        or not media.rights_basis
        or not media.rights_declaration_version
        or media.rights_declared_at is None
        or (media.attribution_required and not media.public_attribution)
    ):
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


def _derivative_manifest_fingerprint(
    derivatives: list[CatalogueMediaDerivative],
) -> bytes:
    manifest = [
        {
            "byte_size": derivative.byte_size,
            "height": derivative.height,
            "id": str(derivative.id),
            "kind": derivative.kind,
            "media_type": derivative.media_type,
            "storage_key": derivative.storage_key,
            "width": derivative.width,
        }
        for derivative in sorted(derivatives, key=lambda value: value.kind)
    ]
    return hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


async def current_selections(
    session: AsyncSession, item_ids: list[UUID] | tuple[UUID, ...]
) -> dict[UUID, IllustrationSelection]:
    """Resolve the exact immutable selection shown by the internal review workflow."""

    unique_ids = list(dict.fromkeys(item_ids))
    if not unique_ids:
        return {}
    result: dict[UUID, IllustrationSelection] = {}
    persisted = (
        await session.execute(
            select(CatalogueItemMediaSelection, CatalogueMedia)
            .join(
                CatalogueMedia, CatalogueMedia.id == CatalogueItemMediaSelection.catalogue_media_id
            )
            .where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(unique_ids),
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
    ).all()
    for selection, media in persisted:
        result[selection.catalogue_item_id] = IllustrationSelection(
            item_id=selection.catalogue_item_id,
            media=media,
            attempt_id=selection.illustration_attempt_id,
            fingerprint=selection.selection_fingerprint,
        )
    unresolved = [item_id for item_id in unique_ids if item_id not in result]
    if not unresolved:
        return result
    rows = (
        await session.execute(
            select(
                CatalogueIllustrationItemPlan.catalogue_item_id,
                CatalogueIllustrationAttempt,
                CatalogueMedia,
            )
            .join(
                CatalogueIllustrationJob,
                CatalogueIllustrationJob.id == CatalogueIllustrationItemPlan.illustration_job_id,
            )
            .join(
                CatalogueIllustrationAttempt,
                (CatalogueIllustrationAttempt.illustration_job_id == CatalogueIllustrationJob.id)
                & (
                    CatalogueIllustrationAttempt.attempt_number
                    == CatalogueIllustrationJob.selected_attempt_number
                ),
            )
            .join(
                CatalogueMedia, CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id
            )
            .where(
                CatalogueIllustrationItemPlan.catalogue_item_id.in_(unresolved),
                CatalogueIllustrationJob.status == CatalogueIllustrationStatus.PUBLISHED,
                CatalogueMedia.content_sha256.is_not(None),
            )
            .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
        )
    ).all()
    for item_id, attempt, media in rows:
        if item_id in result or media.content_sha256 is None:
            continue
        result[item_id] = IllustrationSelection(
            item_id=item_id,
            media=media,
            attempt_id=attempt.id,
            fingerprint=selection_fingerprint(
                item_id=item_id,
                media_id=media.id,
                attempt_id=attempt.id,
                content_sha256=media.content_sha256,
            ),
        )
    missing = [item_id for item_id in unique_ids if item_id not in result]
    if not missing:
        return result
    direct_rows = (
        await session.scalars(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.catalogue_item_id.in_(missing),
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
                CatalogueMedia.is_primary.is_(True),
                CatalogueMedia.content_sha256.is_not(None),
            )
            .order_by(CatalogueMedia.catalogue_item_id, CatalogueMedia.created_at.desc())
        )
    ).all()
    for media in direct_rows:
        if media.catalogue_item_id in result or media.content_sha256 is None:
            continue
        result[media.catalogue_item_id] = IllustrationSelection(
            item_id=media.catalogue_item_id,
            media=media,
            attempt_id=None,
            fingerprint=selection_fingerprint(
                item_id=media.catalogue_item_id,
                media_id=media.id,
                attempt_id=None,
                content_sha256=media.content_sha256,
            ),
        )
    return result


async def active_decisions(
    session: AsyncSession, item_ids: list[UUID] | tuple[UUID, ...]
) -> dict[UUID, CatalogueItemMediaDecision]:
    if not item_ids:
        return {}
    rows = (
        await session.scalars(
            select(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id.in_(item_ids),
                CatalogueItemMediaDecision.superseded_at.is_(None),
            )
        )
    ).all()
    return {row.catalogue_item_id: row for row in rows}


async def set_item_decision(
    session: AsyncSession,
    *,
    item_id: UUID,
    expected_fingerprint: bytes,
    expected_item_lock_version: int,
    decision: str,
    comment: str | None,
    reviewer_user_id: UUID,
    decision_source: str,
    source_ref: str | None = None,
) -> CatalogueItemMediaDecision:
    item = await session.scalar(
        select(CatalogueItem).where(CatalogueItem.id == item_id).with_for_update()
    )
    if item is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_SELECTION_MISSING")
    if item.editorial_state == "deleted":
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_CHANGED")
    if item.lock_version != expected_item_lock_version:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_CHANGED")
    selection = (await current_selections(session, [item_id])).get(item_id)
    if selection is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_SELECTION_MISSING")
    if selection.fingerprint != expected_fingerprint:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_SELECTION_CHANGED")
    if decision not in {"suitable", "replacement_required"}:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_DECISION_INVALID")
    cleaned_comment = comment.strip() if comment else None
    if decision == "replacement_required" and not cleaned_comment:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COMMENT_REQUIRED")
    active = await session.scalar(
        select(CatalogueItemMediaDecision)
        .where(
            CatalogueItemMediaDecision.catalogue_item_id == item_id,
            CatalogueItemMediaDecision.superseded_at.is_(None),
        )
        .with_for_update()
    )
    if (
        active is not None
        and active.selection_fingerprint == selection.fingerprint
        and active.decision == decision
        and active.comment == cleaned_comment
    ):
        return active
    now = utcnow()
    if active is not None:
        active.superseded_at = now
    row = CatalogueItemMediaDecision(
        id=uuid4(),
        catalogue_item_id=item_id,
        catalogue_media_id=selection.media.id,
        illustration_attempt_id=selection.attempt_id,
        content_sha256=selection.media.content_sha256,
        selection_fingerprint=selection.fingerprint,
        decision=decision,
        comment=cleaned_comment,
        reviewer_user_id=reviewer_user_id,
        decision_source=decision_source,
        source_ref=source_ref,
    )
    session.add(row)
    await session.flush()
    return row


async def select_item_media(
    session: AsyncSession,
    *,
    item_id: UUID,
    media_id: UUID,
    selected_by_user_id: UUID,
) -> CatalogueItemMediaSelection:
    """Append an explicit owner selection and retire suitability for the old bytes."""

    item = await session.scalar(
        select(CatalogueItem).where(CatalogueItem.id == item_id).with_for_update()
    )
    if item is None or item.editorial_state == "deleted":
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_SELECTION_INVALID")
    media = await session.scalar(
        select(CatalogueMedia)
        .where(
            CatalogueMedia.id == media_id,
            CatalogueMedia.catalogue_item_id == item_id,
        )
        .with_for_update()
    )
    if media is None or media.processing_status != PUBLISHED_STATUS or media.content_sha256 is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_SELECTION_INVALID")
    fingerprint = selection_fingerprint(
        item_id=item_id,
        media_id=media.id,
        attempt_id=None,
        content_sha256=media.content_sha256,
    )
    active = await session.scalar(
        select(CatalogueItemMediaSelection)
        .where(
            CatalogueItemMediaSelection.catalogue_item_id == item_id,
            CatalogueItemMediaSelection.superseded_at.is_(None),
        )
        .with_for_update()
    )
    if active is not None and active.selection_fingerprint == fingerprint:
        return active
    now = utcnow()
    if active is not None:
        active.superseded_at = now
    decision = await session.scalar(
        select(CatalogueItemMediaDecision)
        .where(
            CatalogueItemMediaDecision.catalogue_item_id == item_id,
            CatalogueItemMediaDecision.superseded_at.is_(None),
        )
        .with_for_update()
    )
    if decision is not None:
        decision.superseded_at = now
    row = CatalogueItemMediaSelection(
        id=uuid4(),
        catalogue_item_id=item_id,
        catalogue_media_id=media.id,
        illustration_attempt_id=None,
        content_sha256=media.content_sha256,
        selection_fingerprint=fingerprint,
        source="manual_upload",
        selected_by_user_id=selected_by_user_id,
    )
    session.add(row)
    await session.flush()
    return row


async def latest_item_publications(
    session: AsyncSession, item_ids: list[UUID] | tuple[UUID, ...]
) -> dict[UUID, CatalogueMediaItemPublication]:
    unique_ids = list(dict.fromkeys(item_ids))
    if not unique_ids:
        return {}
    latest = (
        select(
            CatalogueMediaItemPublication.catalogue_item_id.label("catalogue_item_id"),
            CatalogueMediaItemPublication.event_number.label("event_number"),
        )
        .where(CatalogueMediaItemPublication.catalogue_item_id.in_(unique_ids))
        .distinct(CatalogueMediaItemPublication.catalogue_item_id)
        .order_by(
            CatalogueMediaItemPublication.catalogue_item_id,
            CatalogueMediaItemPublication.event_number.desc(),
        )
        .subquery()
    )
    rows = (
        await session.scalars(
            select(CatalogueMediaItemPublication).join(
                latest,
                (latest.c.catalogue_item_id == CatalogueMediaItemPublication.catalogue_item_id)
                & (latest.c.event_number == CatalogueMediaItemPublication.event_number),
            )
        )
    ).all()
    return {row.catalogue_item_id: row for row in rows}


async def item_publication_readiness(
    session: AsyncSession,
    item_id: UUID,
    *,
    lock_for_publication: bool = False,
    _continuing: CatalogueMediaItemPublication | None = None,
) -> ItemPublicationReadiness:
    item_statement = select(CatalogueItem).where(CatalogueItem.id == item_id)
    if lock_for_publication:
        item_statement = item_statement.with_for_update()
    item = await session.scalar(item_statement)
    if item is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_UNKNOWN")

    blockers: list[str] = []
    if item.editorial_state != "published":
        blockers.append("item_not_published")
    if item.merged_into_id is not None:
        blockers.append("item_merged")
    manufacturer = await session.get(CatalogueManufacturer, item.manufacturer_id)
    if manufacturer is None or manufacturer.editorial_state != "published":
        blockers.append("manufacturer_not_published")
    if item.series_id is not None:
        series = await session.get(CatalogueSeries, item.series_id)
        if series is None or series.editorial_state != "published":
            blockers.append("series_not_published")

    if _continuing is None:
        selection = (await current_selections(session, [item_id])).get(item_id)
        decision = (await active_decisions(session, [item_id])).get(item_id)
        persisted_selection = await session.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id == item_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
    else:
        # A title edit continues the public checkpoint, even when there is a different
        # current selection. Callers must first prove the old checkpoint via the public resolver.
        if (
            _continuing.catalogue_item_id != item_id
            or _continuing.selection_id is None
            or _continuing.decision_id is None
            or _continuing.catalogue_media_id is None
        ):
            raise CatalogueIllustrationReviewError("CATALOGUE_AUTHORING_PUBLICATION_CHANGED")
        persisted_selection = await session.get(
            CatalogueItemMediaSelection, _continuing.selection_id
        )
        decision = await session.get(CatalogueItemMediaDecision, _continuing.decision_id)
        media = await session.get(CatalogueMedia, _continuing.catalogue_media_id)
        if persisted_selection is None or decision is None or media is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_AUTHORING_PUBLICATION_CHANGED")
        selection = IllustrationSelection(
            item_id,
            media,
            persisted_selection.illustration_attempt_id,
            persisted_selection.selection_fingerprint,
        )
    canonical_media: CatalogueMedia | None = None
    derivative_manifest: list[dict[str, object]] = []
    current_review_fingerprint: bytes | None = None
    canonical_review_fingerprint: bytes | None = None
    derivative_manifest_fingerprint: bytes | None = None
    if selection is None:
        blockers.append("selection_missing")
    else:
        media = selection.media
        if media.content_sha256 is None:
            blockers.append("checksum_missing")
        else:
            current_review_fingerprint = review_fingerprint(media)
            if media.review_fingerprint != current_review_fingerprint:
                blockers.append("media_review_stale")
        if media.processing_status != PUBLISHED_STATUS:
            blockers.append("media_not_approved")
        if not _publication_rights_complete(media):
            blockers.append("rights_incomplete")
        if media.content_kind not in {"photograph", "prototype_illustration"}:
            blockers.append("content_kind_invalid")
        canonical_media = await session.get(CatalogueMedia, media.duplicate_of_id or media.id)
        if canonical_media is None or canonical_media.processing_status != PUBLISHED_STATUS:
            blockers.append("canonical_media_not_approved")
        else:
            if canonical_media.content_sha256 is not None:
                canonical_review_fingerprint = review_fingerprint(canonical_media)
                if canonical_media.review_fingerprint != canonical_review_fingerprint:
                    blockers.append("canonical_review_stale")
            if (
                canonical_media.content_sha256 != media.content_sha256
                or canonical_media.content_kind not in {"photograph", "prototype_illustration"}
            ):
                blockers.append("canonical_media_mismatch")
            if not _publication_rights_complete(canonical_media):
                blockers.append("canonical_rights_incomplete")
            derivatives = (
                await session.scalars(
                    select(CatalogueMediaDerivative)
                    .where(CatalogueMediaDerivative.catalogue_media_id == canonical_media.id)
                    .order_by(CatalogueMediaDerivative.kind)
                )
            ).all()
            derivative_manifest = [
                {
                    "byte_size": derivative.byte_size,
                    "height": derivative.height,
                    "id": str(derivative.id),
                    "kind": derivative.kind,
                    "media_type": derivative.media_type,
                    "storage_key": derivative.storage_key,
                    "width": derivative.width,
                }
                for derivative in derivatives
            ]
            derivative_manifest_fingerprint = _derivative_manifest_fingerprint(list(derivatives))
            if {derivative.kind for derivative in derivatives} < {
                "thumbnail",
                "gallery",
                "detail",
            }:
                blockers.append("derivatives_incomplete")
        if decision is None:
            blockers.append("suitability_missing")
        elif (
            decision.catalogue_media_id != media.id
            or decision.selection_fingerprint != selection.fingerprint
            or decision.content_sha256 != media.content_sha256
        ):
            blockers.append("suitability_stale")
        elif decision.decision == "replacement_required":
            blockers.append("replacement_required")

    facts_fingerprint = item_facts_fingerprint(item)
    record = {
        "blockers": blockers,
        "canonical_media": (
            {
                "content_kind": canonical_media.content_kind,
                "content_sha256": (
                    canonical_media.content_sha256.hex() if canonical_media.content_sha256 else None
                ),
                "id": str(canonical_media.id),
                "processing_status": canonical_media.processing_status,
                "review_fingerprint": (
                    canonical_review_fingerprint.hex() if canonical_review_fingerprint else None
                ),
                "rights_declared_at": (
                    canonical_media.rights_declared_at.isoformat()
                    if canonical_media.rights_declared_at
                    else None
                ),
                "rights_declaration_version": canonical_media.rights_declaration_version,
            }
            if canonical_media
            else None
        ),
        "decision": (
            {
                "content_sha256": decision.content_sha256.hex(),
                "decision": decision.decision,
                "id": str(decision.id),
                "selection_fingerprint": decision.selection_fingerprint.hex(),
            }
            if decision
            else None
        ),
        "derivatives": derivative_manifest,
        "item_facts_fingerprint": facts_fingerprint.hex(),
        "item_id": str(item.id),
        "media": (
            {
                "content_kind": selection.media.content_kind,
                "content_sha256": (
                    selection.media.content_sha256.hex() if selection.media.content_sha256 else None
                ),
                "id": str(selection.media.id),
                "processing_status": selection.media.processing_status,
                "review_fingerprint": (
                    current_review_fingerprint.hex() if current_review_fingerprint else None
                ),
                "rights_declared_at": (
                    selection.media.rights_declared_at.isoformat()
                    if selection.media.rights_declared_at
                    else None
                ),
            }
            if selection
            else None
        ),
        "selection_fingerprint": selection.fingerprint.hex() if selection else None,
    }
    fingerprint = hashlib.sha256(
        json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    latest_publication = (await latest_item_publications(session, [item_id])).get(item_id)
    publication_record = {
        "latest_event": (
            {
                "event_number": latest_publication.event_number,
                "event_type": latest_publication.event_type,
                "id": str(latest_publication.id),
            }
            if latest_publication is not None
            else None
        ),
        "readiness_fingerprint": fingerprint.hex(),
    }
    publication_fingerprint = hashlib.sha256(
        json.dumps(publication_record, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    return ItemPublicationReadiness(
        item=item,
        selection=selection,
        decision=decision,
        persisted_selection=persisted_selection,
        blockers=tuple(blockers),
        media_review_fingerprint=current_review_fingerprint,
        canonical_review_fingerprint=canonical_review_fingerprint,
        derivative_manifest_fingerprint=derivative_manifest_fingerprint,
        item_facts_fingerprint=facts_fingerprint,
        fingerprint=fingerprint,
        publication_fingerprint=publication_fingerprint,
        latest_publication=latest_publication,
    )


async def item_publication_readiness_many(
    session: AsyncSession,
    item_ids: list[UUID] | tuple[UUID, ...],
) -> dict[UUID, ItemPublicationReadiness]:
    """Compute exact publication readiness for a bounded item set without an item query loop.

    This is the read-only companion to :func:`item_publication_readiness`.  Publication itself
    continues to use the single-item, lock-taking path above.  The queue and batch preview need the
    same blockers and fingerprints, but must not multiply database work by the number of selected
    cards.
    """

    unique_ids = list(dict.fromkeys(item_ids))
    if not unique_ids:
        return {}

    item_rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer.editorial_state.label("manufacturer_state"),
                CatalogueSeries.editorial_state.label("series_state"),
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(CatalogueItem.id.in_(unique_ids))
        )
    ).all()
    items = {
        item.id: (item, manufacturer_state, series_state)
        for item, manufacturer_state, series_state in item_rows
    }
    selections = await current_selections(session, unique_ids)
    decisions = await active_decisions(session, unique_ids)
    persisted_rows = (
        await session.scalars(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(unique_ids),
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
    ).all()
    persisted = {row.catalogue_item_id: row for row in persisted_rows}
    latest_publications = await latest_item_publications(session, unique_ids)

    canonical_ids = {
        selection.media.duplicate_of_id or selection.media.id for selection in selections.values()
    }
    canonical_media = {
        row.id: row
        for row in await session.scalars(
            select(CatalogueMedia).where(CatalogueMedia.id.in_(canonical_ids))
        )
    }
    derivative_rows = (
        await session.scalars(
            select(CatalogueMediaDerivative)
            .where(CatalogueMediaDerivative.catalogue_media_id.in_(canonical_ids))
            .order_by(
                CatalogueMediaDerivative.catalogue_media_id,
                CatalogueMediaDerivative.kind,
            )
        )
    ).all()
    derivatives_by_media: dict[UUID, list[CatalogueMediaDerivative]] = {}
    for derivative in derivative_rows:
        derivatives_by_media.setdefault(derivative.catalogue_media_id, []).append(derivative)

    result: dict[UUID, ItemPublicationReadiness] = {}
    for item_id in unique_ids:
        loaded = items.get(item_id)
        if loaded is None:
            continue
        item, manufacturer_state, series_state = loaded
        selection = selections.get(item_id)
        decision = decisions.get(item_id)
        blockers: list[str] = []
        if item.editorial_state != "published":
            blockers.append("item_not_published")
        if item.merged_into_id is not None:
            blockers.append("item_merged")
        if manufacturer_state != "published":
            blockers.append("manufacturer_not_published")
        if item.series_id is not None and series_state != "published":
            blockers.append("series_not_published")

        canonical: CatalogueMedia | None = None
        derivative_manifest: list[dict[str, object]] = []
        current_review_fingerprint: bytes | None = None
        canonical_review_fingerprint: bytes | None = None
        derivative_manifest_fingerprint: bytes | None = None
        if selection is None:
            blockers.append("selection_missing")
        else:
            media = selection.media
            if media.content_sha256 is None:
                blockers.append("checksum_missing")
            else:
                current_review_fingerprint = review_fingerprint(media)
                if media.review_fingerprint != current_review_fingerprint:
                    blockers.append("media_review_stale")
            if media.processing_status != PUBLISHED_STATUS:
                blockers.append("media_not_approved")
            if not _publication_rights_complete(media):
                blockers.append("rights_incomplete")
            if media.content_kind not in {"photograph", "prototype_illustration"}:
                blockers.append("content_kind_invalid")
            canonical = canonical_media.get(media.duplicate_of_id or media.id)
            if canonical is None or canonical.processing_status != PUBLISHED_STATUS:
                blockers.append("canonical_media_not_approved")
            else:
                if canonical.content_sha256 is not None:
                    canonical_review_fingerprint = review_fingerprint(canonical)
                    if canonical.review_fingerprint != canonical_review_fingerprint:
                        blockers.append("canonical_review_stale")
                if (
                    canonical.content_sha256 != media.content_sha256
                    or canonical.content_kind not in {"photograph", "prototype_illustration"}
                ):
                    blockers.append("canonical_media_mismatch")
                if not _publication_rights_complete(canonical):
                    blockers.append("canonical_rights_incomplete")
                derivatives = derivatives_by_media.get(canonical.id, [])
                derivative_manifest = [
                    {
                        "byte_size": derivative.byte_size,
                        "height": derivative.height,
                        "id": str(derivative.id),
                        "kind": derivative.kind,
                        "media_type": derivative.media_type,
                        "storage_key": derivative.storage_key,
                        "width": derivative.width,
                    }
                    for derivative in derivatives
                ]
                derivative_manifest_fingerprint = _derivative_manifest_fingerprint(derivatives)
                if {derivative.kind for derivative in derivatives} < {
                    "thumbnail",
                    "gallery",
                    "detail",
                }:
                    blockers.append("derivatives_incomplete")
            if decision is None:
                blockers.append("suitability_missing")
            elif (
                decision.catalogue_media_id != media.id
                or decision.selection_fingerprint != selection.fingerprint
                or decision.content_sha256 != media.content_sha256
            ):
                blockers.append("suitability_stale")
            elif decision.decision == "replacement_required":
                blockers.append("replacement_required")

        facts_fingerprint = item_facts_fingerprint(item)
        record = {
            "blockers": blockers,
            "canonical_media": (
                {
                    "content_kind": canonical.content_kind,
                    "content_sha256": (
                        canonical.content_sha256.hex() if canonical.content_sha256 else None
                    ),
                    "id": str(canonical.id),
                    "processing_status": canonical.processing_status,
                    "review_fingerprint": (
                        canonical_review_fingerprint.hex() if canonical_review_fingerprint else None
                    ),
                    "rights_declared_at": (
                        canonical.rights_declared_at.isoformat()
                        if canonical.rights_declared_at
                        else None
                    ),
                    "rights_declaration_version": canonical.rights_declaration_version,
                }
                if canonical
                else None
            ),
            "decision": (
                {
                    "content_sha256": decision.content_sha256.hex(),
                    "decision": decision.decision,
                    "id": str(decision.id),
                    "selection_fingerprint": decision.selection_fingerprint.hex(),
                }
                if decision
                else None
            ),
            "derivatives": derivative_manifest,
            "item_facts_fingerprint": facts_fingerprint.hex(),
            "item_id": str(item.id),
            "media": (
                {
                    "content_kind": selection.media.content_kind,
                    "content_sha256": (
                        selection.media.content_sha256.hex()
                        if selection.media.content_sha256
                        else None
                    ),
                    "id": str(selection.media.id),
                    "processing_status": selection.media.processing_status,
                    "review_fingerprint": (
                        current_review_fingerprint.hex() if current_review_fingerprint else None
                    ),
                    "rights_declared_at": (
                        selection.media.rights_declared_at.isoformat()
                        if selection.media.rights_declared_at
                        else None
                    ),
                }
                if selection
                else None
            ),
            "selection_fingerprint": selection.fingerprint.hex() if selection else None,
        }
        fingerprint = hashlib.sha256(
            json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        ).digest()
        latest = latest_publications.get(item_id)
        publication_fingerprint = hashlib.sha256(
            json.dumps(
                {
                    "latest_event": (
                        {
                            "event_number": latest.event_number,
                            "event_type": latest.event_type,
                            "id": str(latest.id),
                        }
                        if latest is not None
                        else None
                    ),
                    "readiness_fingerprint": fingerprint.hex(),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).digest()
        result[item_id] = ItemPublicationReadiness(
            item=item,
            selection=selection,
            decision=decision,
            persisted_selection=persisted.get(item_id),
            blockers=tuple(blockers),
            media_review_fingerprint=current_review_fingerprint,
            canonical_review_fingerprint=canonical_review_fingerprint,
            derivative_manifest_fingerprint=derivative_manifest_fingerprint,
            item_facts_fingerprint=facts_fingerprint,
            fingerprint=fingerprint,
            publication_fingerprint=publication_fingerprint,
            latest_publication=latest,
        )
    return result


async def publish_item(
    session: AsyncSession,
    *,
    item_id: UUID,
    expected_readiness_fingerprint: bytes,
    publisher_user_id: UUID,
) -> CatalogueMediaItemPublication:
    readiness = await item_publication_readiness(session, item_id, lock_for_publication=True)
    latest = readiness.latest_publication
    if (
        latest is not None
        and latest.event_type == "published"
        and latest.policy_version == ITEM_PUBLICATION_POLICY_VERSION
        and latest.publication_request_fingerprint == expected_readiness_fingerprint
        and latest.readiness_fingerprint == readiness.fingerprint
    ):
        return latest
    if readiness.publication_fingerprint != expected_readiness_fingerprint:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE")
    if not readiness.ready or readiness.selection is None or readiness.decision is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_NOT_READY")
    if (
        readiness.media_review_fingerprint is None
        or readiness.canonical_review_fingerprint is None
        or readiness.derivative_manifest_fingerprint is None
    ):
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_NOT_READY")

    persisted_selection = readiness.persisted_selection
    if persisted_selection is None:
        selection = readiness.selection
        persisted_selection = CatalogueItemMediaSelection(
            id=uuid4(),
            catalogue_item_id=item_id,
            catalogue_media_id=selection.media.id,
            illustration_attempt_id=selection.attempt_id,
            content_sha256=selection.media.content_sha256,
            selection_fingerprint=selection.fingerprint,
            source="factory" if selection.attempt_id else "migration",
            selected_by_user_id=publisher_user_id,
        )
        session.add(persisted_selection)
        await session.flush()

    if (
        latest is not None
        and latest.event_type == "published"
        and latest.policy_version == ITEM_PUBLICATION_POLICY_VERSION
        and latest.readiness_fingerprint == readiness.fingerprint
    ):
        return latest
    event = CatalogueMediaItemPublication(
        id=uuid4(),
        catalogue_item_id=item_id,
        event_number=(latest.event_number + 1) if latest else 1,
        event_type="published",
        policy_version=ITEM_PUBLICATION_POLICY_VERSION,
        catalogue_media_id=readiness.selection.media.id,
        decision_id=readiness.decision.id,
        selection_id=persisted_selection.id,
        content_sha256=readiness.selection.media.content_sha256,
        selection_fingerprint=readiness.selection.fingerprint,
        media_review_fingerprint=readiness.media_review_fingerprint,
        canonical_review_fingerprint=readiness.canonical_review_fingerprint,
        derivative_manifest_fingerprint=readiness.derivative_manifest_fingerprint,
        item_facts_fingerprint=readiness.item_facts_fingerprint,
        readiness_fingerprint=readiness.fingerprint,
        publication_request_fingerprint=readiness.publication_fingerprint,
        actor_user_id=publisher_user_id,
    )
    session.add(event)
    await session.flush()
    return event


async def revoke_item_publication(
    session: AsyncSession,
    *,
    item_id: UUID,
    revoker_user_id: UUID,
    reason: str,
) -> CatalogueMediaItemPublication:
    item = await session.scalar(
        select(CatalogueItem).where(CatalogueItem.id == item_id).with_for_update()
    )
    if item is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_ITEM_UNKNOWN")
    cleaned = reason.strip()
    if not cleaned:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_UNPUBLISH_REASON_REQUIRED")
    latest = (await latest_item_publications(session, [item_id])).get(item_id)
    if latest is not None and latest.event_type == "revoked":
        return latest
    event = CatalogueMediaItemPublication(
        id=uuid4(),
        catalogue_item_id=item_id,
        event_number=(latest.event_number + 1) if latest else 1,
        event_type="revoked",
        policy_version=ITEM_PUBLICATION_POLICY_VERSION,
        actor_user_id=revoker_user_id,
        reason=cleaned,
    )
    session.add(event)
    await session.flush()
    return event


async def editable_item_publication(
    session: AsyncSession, item_id: UUID
) -> CatalogueMediaItemPublication | None:
    """Find an independently published image actually visible before an item is edited."""
    prior = (await latest_item_publications(session, [item_id])).get(item_id)
    if prior is None or prior.event_type != "published":
        return None
    projected = await public_rows_from_cohort_publications(
        session, [item_id], derivative_kind="detail"
    )
    return prior if item_id in projected else None


async def continue_item_publication(
    session: AsyncSession,
    *,
    previous: CatalogueMediaItemPublication,
    actor_id: UUID,
) -> CatalogueMediaItemPublication:
    """Append a v1 checkpoint for the same exact published selection and its new display facts.

    The caller holds the item lock from the version check, proved the previous authorization
    before the edit, and classified the normalized item diff as editorial.
    """
    item_id = previous.catalogue_item_id
    readiness = await item_publication_readiness(session, item_id, _continuing=previous)
    if (
        not readiness.ready
        or readiness.latest_publication is not previous
        or readiness.media_review_fingerprint != previous.media_review_fingerprint
        or readiness.canonical_review_fingerprint != previous.canonical_review_fingerprint
        or readiness.derivative_manifest_fingerprint != previous.derivative_manifest_fingerprint
    ):
        raise CatalogueIllustrationReviewError("CATALOGUE_AUTHORING_PUBLICATION_CHANGED")
    event = CatalogueMediaItemPublication(
        id=uuid4(),
        catalogue_item_id=item_id,
        event_number=previous.event_number + 1,
        event_type="published",
        policy_version=previous.policy_version,
        catalogue_media_id=previous.catalogue_media_id,
        decision_id=previous.decision_id,
        selection_id=previous.selection_id,
        content_sha256=previous.content_sha256,
        selection_fingerprint=previous.selection_fingerprint,
        media_review_fingerprint=previous.media_review_fingerprint,
        canonical_review_fingerprint=previous.canonical_review_fingerprint,
        derivative_manifest_fingerprint=previous.derivative_manifest_fingerprint,
        item_facts_fingerprint=readiness.item_facts_fingerprint,
        readiness_fingerprint=readiness.fingerprint,
        publication_request_fingerprint=readiness.publication_fingerprint,
        actor_user_id=actor_id,
    )
    session.add(event)
    await session.flush()
    if item_id not in await public_rows_from_cohort_publications(
        session, [item_id], derivative_kind="detail"
    ):
        raise CatalogueIllustrationReviewError("CATALOGUE_AUTHORING_PUBLICATION_CHANGED")
    return event


async def cohort_item_ids(
    session: AsyncSession,
    scope_kind: str,
    scope_key: str,
    *,
    lock_for_publication: bool = False,
) -> tuple[UUID, ...]:
    async def _lock_items(item_ids: tuple[UUID, ...]) -> None:
        if not item_ids:
            return
        # Scope writes lock items before their groups or taxonomy parents.
        # Keep UUID order across overlapping scopes and permit FK references
        # to these unchanged primary keys from another scope's revision.
        await session.execute(
            select(CatalogueItem.id)
            .where(CatalogueItem.id.in_(item_ids))
            .order_by(CatalogueItem.id)
            .with_for_update(key_share=True)
        )

    async def _presentation_group_ids(group_id: UUID) -> tuple[UUID, ...]:
        return tuple(
            await session.scalars(
                select(CataloguePresentationGroupItem.catalogue_item_id)
                .join(
                    CatalogueItem,
                    CatalogueItem.id == CataloguePresentationGroupItem.catalogue_item_id,
                )
                .join(
                    CatalogueManufacturer,
                    CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                )
                .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                .where(
                    CataloguePresentationGroupItem.presentation_group_id == group_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                    CatalogueManufacturer.editorial_state == "published",
                    or_(
                        CatalogueItem.series_id.is_(None),
                        CatalogueSeries.editorial_state == "published",
                    ),
                )
                .order_by(CataloguePresentationGroupItem.ordinal)
            )
        )

    if scope_kind == "presentation_group":
        statement = select(CataloguePresentationGroup).where(
            CataloguePresentationGroup.key == scope_key,
            CataloguePresentationGroup.editorial_state == "published",
        )
        group = await session.scalar(statement)
        if group is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")
        item_ids = await _presentation_group_ids(group.id)
        if lock_for_publication:
            await _lock_items(item_ids)
            # A writer can commit while the item locks are pending. Lock the
            # group and reject changed membership instead of locking new rows
            # while holding a group lock another writer may need.
            current_group = await session.scalar(statement.with_for_update())
            if (
                current_group is None
                or current_group.id != group.id
                or await _presentation_group_ids(group.id) != item_ids
            ):
                raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_STALE")
        return item_ids
    if scope_kind == "series":
        try:
            series_id = UUID(scope_key)
        except ValueError as exc:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN") from exc
        series_statement = (
            select(CatalogueSeries)
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueSeries.manufacturer_id,
            )
            .where(
                CatalogueSeries.id == series_id,
                CatalogueSeries.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
            )
        )
        series = await session.scalar(series_statement)
        if series is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")

        async def _series_ids() -> tuple[UUID, ...]:
            return tuple(
                await session.scalars(
                    select(CatalogueItem.id)
                    .where(
                        CatalogueItem.series_id == series_id,
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                    )
                    .order_by(CatalogueItem.id)
                )
            )

        item_ids = await _series_ids()
        if lock_for_publication:
            await _lock_items(item_ids)
            current_series = await session.scalar(
                series_statement.with_for_update(of=CatalogueSeries)
            )
            if current_series is None:
                raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_STALE")
            # The authoring path uses the same series-then-manufacturer order.
            current_manufacturer = await session.scalar(
                select(CatalogueManufacturer.id)
                .where(
                    CatalogueManufacturer.id == current_series.manufacturer_id,
                    CatalogueManufacturer.editorial_state == "published",
                )
                .with_for_update()
            )
            if current_manufacturer is None or await _series_ids() != item_ids:
                raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_STALE")
        return item_ids
    if scope_kind == "manufacturer":
        try:
            manufacturer_id = UUID(scope_key)
        except ValueError as exc:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN") from exc
        manufacturer_statement = select(CatalogueManufacturer.id).where(
            CatalogueManufacturer.id == manufacturer_id,
            CatalogueManufacturer.editorial_state == "published",
        )
        manufacturer = await session.scalar(manufacturer_statement)
        if manufacturer is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")

        async def _manufacturer_ids() -> tuple[UUID, ...]:
            return tuple(
                await session.scalars(
                    select(CatalogueItem.id)
                    .where(
                        CatalogueItem.manufacturer_id == manufacturer_id,
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                    )
                    .order_by(CatalogueItem.display_order, CatalogueItem.id)
                )
            )

        item_ids = await _manufacturer_ids()
        if lock_for_publication:
            await _lock_items(item_ids)
            current_manufacturer = await session.scalar(manufacturer_statement.with_for_update())
            if current_manufacturer is None or await _manufacturer_ids() != item_ids:
                raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_STALE")
        return item_ids
    raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_KIND_INVALID")


async def cohort_readiness(
    session: AsyncSession,
    scope_kind: str,
    scope_key: str,
    *,
    item_ids: tuple[UUID, ...] | None = None,
) -> CohortReadiness:
    if item_ids is None:
        item_ids = await cohort_item_ids(session, scope_kind, scope_key)
    selections = await current_selections(session, item_ids)
    decisions = await active_decisions(session, item_ids)
    canonical_media_ids = {
        selection.media.duplicate_of_id or selection.media.id for selection in selections.values()
    }
    canonical_media = {
        media.id: media
        for media in (
            await session.scalars(
                select(CatalogueMedia).where(CatalogueMedia.id.in_(canonical_media_ids))
            )
        ).all()
    }
    derivative_rows = (
        await session.execute(
            select(
                CatalogueMediaDerivative.catalogue_media_id, CatalogueMediaDerivative.kind
            ).where(CatalogueMediaDerivative.catalogue_media_id.in_(canonical_media_ids))
        )
    ).all()
    derivative_kinds: dict[UUID, set[str]] = {}
    for media_id, kind in derivative_rows:
        derivative_kinds.setdefault(media_id, set()).add(kind)
    ready = missing = review = replacement = 0
    records: list[dict[str, object]] = []
    for item_id in item_ids:
        selection = selections.get(item_id)
        decision = decisions.get(item_id)
        state = "missing"
        if selection is None:
            missing += 1
        elif (
            decision is None
            or decision.selection_fingerprint != selection.fingerprint
            or decision.content_sha256 != selection.media.content_sha256
        ):
            review += 1
            state = "requires_review"
        elif decision.decision == "replacement_required":
            replacement += 1
            state = "replacement_required"
        elif (
            canonical_media.get(selection.media.duplicate_of_id or selection.media.id) is None
            or canonical_media[
                selection.media.duplicate_of_id or selection.media.id
            ].processing_status
            != PUBLISHED_STATUS
        ):
            review += 1
            state = "requires_review"
        elif derivative_kinds.get(selection.media.duplicate_of_id or selection.media.id, set()) < {
            "thumbnail",
            "gallery",
            "detail",
        }:
            review += 1
            state = "requires_review"
        else:
            ready += 1
            state = "suitable"
        records.append(
            {
                "decision_id": str(decision.id) if decision else None,
                "item_id": str(item_id),
                "selection": selection.fingerprint.hex() if selection else None,
                "state": state,
            }
        )
    fingerprint = hashlib.sha256(
        json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    return CohortReadiness(
        scope_kind=scope_kind,
        scope_key=scope_key,
        item_ids=item_ids,
        ready_count=ready,
        missing_count=missing,
        requires_review_count=review,
        replacement_required_count=replacement,
        fingerprint=fingerprint,
    )


async def publish_cohort(
    session: AsyncSession,
    *,
    scope_kind: str,
    scope_key: str,
    expected_readiness_fingerprint: bytes,
    publisher_user_id: UUID,
) -> CatalogueMediaCohortPublication:
    item_ids = await cohort_item_ids(session, scope_kind, scope_key, lock_for_publication=True)

    # Materialize legacy factory/is_primary resolution as an explicit selection before the final
    # readiness calculation. Item locks make this authoritative for the transaction; history and
    # the legacy fallback remain intact.
    selections = await current_selections(session, item_ids)
    persisted = {
        row.catalogue_item_id: row
        for row in (
            await session.scalars(
                select(CatalogueItemMediaSelection).where(
                    CatalogueItemMediaSelection.catalogue_item_id.in_(item_ids),
                    CatalogueItemMediaSelection.superseded_at.is_(None),
                )
            )
        ).all()
    }
    for item_id, selection in selections.items():
        if item_id in persisted:
            continue
        selection_row = CatalogueItemMediaSelection(
            id=uuid4(),
            catalogue_item_id=item_id,
            catalogue_media_id=selection.media.id,
            illustration_attempt_id=selection.attempt_id,
            content_sha256=selection.media.content_sha256,
            selection_fingerprint=selection.fingerprint,
            source="factory" if selection.attempt_id else "migration",
            selected_by_user_id=publisher_user_id,
        )
        session.add(selection_row)
        persisted[item_id] = selection_row
    await session.flush()

    readiness = await cohort_readiness(session, scope_kind, scope_key, item_ids=item_ids)
    if readiness.fingerprint != expected_readiness_fingerprint:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_STALE")
    if not readiness.ready:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_NOT_READY")
    active = await session.scalar(
        select(CatalogueMediaCohortPublication)
        .where(
            CatalogueMediaCohortPublication.scope_kind == scope_kind,
            CatalogueMediaCohortPublication.scope_key == scope_key,
            CatalogueMediaCohortPublication.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if (
        active is not None
        and active.policy_version == PUBLIC_MEDIA_POLICY_VERSION
        and active.readiness_fingerprint == readiness.fingerprint
        and active.item_count == len(readiness.item_ids)
    ):
        return active
    if active is not None:
        active.revoked_at = utcnow()
        active.revoked_by_user_id = publisher_user_id
        active.revocation_reason = "superseded by changed cohort readiness"
    publication = CatalogueMediaCohortPublication(
        id=uuid4(),
        scope_kind=scope_kind,
        scope_key=scope_key,
        policy_version=PUBLIC_MEDIA_POLICY_VERSION,
        item_count=len(readiness.item_ids),
        readiness_fingerprint=readiness.fingerprint,
        published_by_user_id=publisher_user_id,
        published_at=utcnow(),
    )
    session.add(publication)
    await session.flush()
    selections = await current_selections(session, list(readiness.item_ids))
    decisions = await active_decisions(session, list(readiness.item_ids))
    for ordinal, item_id in enumerate(readiness.item_ids, start=1):
        selection = selections[item_id]
        decision = decisions[item_id]
        persisted_selection = persisted[item_id]
        session.add(
            CatalogueMediaCohortPublicationItem(
                publication_id=publication.id,
                catalogue_item_id=item_id,
                catalogue_media_id=selection.media.id,
                decision_id=decision.id,
                selection_id=persisted_selection.id,
                ordinal=ordinal,
                content_sha256=selection.media.content_sha256,
                selection_fingerprint=selection.fingerprint,
            )
        )
    return publication


async def unpublish_cohort(
    session: AsyncSession,
    *,
    scope_kind: str,
    scope_key: str,
    revoker_user_id: UUID,
    reason: str,
) -> CatalogueMediaCohortPublication:
    row = await session.scalar(
        select(CatalogueMediaCohortPublication)
        .where(
            CatalogueMediaCohortPublication.scope_kind == scope_kind,
            CatalogueMediaCohortPublication.scope_key == scope_key,
            CatalogueMediaCohortPublication.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if row is None:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_NOT_PUBLISHED")
    cleaned = reason.strip()
    if not cleaned:
        raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_UNPUBLISH_REASON_REQUIRED")
    row.revoked_at = utcnow()
    row.revoked_by_user_id = revoker_user_id
    row.revocation_reason = cleaned
    return row


async def public_rows_from_cohort_publications(
    session: AsyncSession,
    item_ids: list[UUID],
    *,
    derivative_kind: str,
    zoom_keys: dict[UUID, str] | None = None,
) -> dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]]:
    requested = set(item_ids)
    if not requested:
        return {}

    # Fold both publication sources into one query so Catalogue and Exchange keep the established
    # public-read budget. Any per-item event, including revocation or invalid history, blocks
    # fallback to an older cohort grant for that item.
    latest_event_numbers = (
        select(
            CatalogueMediaItemPublication.catalogue_item_id.label("catalogue_item_id"),
            func.max(CatalogueMediaItemPublication.event_number).label("event_number"),
        )
        .where(CatalogueMediaItemPublication.catalogue_item_id.in_(requested))
        .group_by(CatalogueMediaItemPublication.catalogue_item_id)
        .subquery()
    )
    item_candidates = (
        select(
            literal("item").label("source"),
            literal(None).label("scope_kind"),
            literal(None).label("scope_key"),
            CatalogueMediaItemPublication.catalogue_item_id.label("catalogue_item_id"),
            func.coalesce(CatalogueMedia.duplicate_of_id, CatalogueMedia.id).label(
                "canonical_media_id"
            ),
            CatalogueMediaItemPublication.item_facts_fingerprint.label("item_facts_fingerprint"),
            CatalogueMediaItemPublication.content_sha256.label("content_sha256"),
            CatalogueMediaItemPublication.canonical_review_fingerprint.label(
                "canonical_review_fingerprint"
            ),
            CatalogueMediaItemPublication.derivative_manifest_fingerprint.label(
                "derivative_manifest_fingerprint"
            ),
        )
        .join(
            latest_event_numbers,
            (
                latest_event_numbers.c.catalogue_item_id
                == CatalogueMediaItemPublication.catalogue_item_id
            )
            & (latest_event_numbers.c.event_number == CatalogueMediaItemPublication.event_number),
        )
        .join(
            CatalogueItemMediaSelection,
            CatalogueItemMediaSelection.id == CatalogueMediaItemPublication.selection_id,
        )
        .join(
            CatalogueItemMediaDecision,
            CatalogueItemMediaDecision.id == CatalogueMediaItemPublication.decision_id,
        )
        .join(
            CatalogueMedia,
            CatalogueMedia.id == CatalogueMediaItemPublication.catalogue_media_id,
        )
        .where(
            CatalogueMediaItemPublication.event_type == "published",
            CatalogueMediaItemPublication.policy_version == ITEM_PUBLICATION_POLICY_VERSION,
            CatalogueMedia.content_sha256 == CatalogueMediaItemPublication.content_sha256,
            CatalogueMedia.review_fingerprint
            == CatalogueMediaItemPublication.media_review_fingerprint,
            CatalogueMedia.processing_status == PUBLISHED_STATUS,
            CatalogueMedia.rights_confirmed.is_(True),
            CatalogueMedia.rights_basis.is_not(None),
            CatalogueMedia.rights_declared_at.is_not(None),
            CatalogueItemMediaSelection.catalogue_item_id
            == CatalogueMediaItemPublication.catalogue_item_id,
            CatalogueItemMediaSelection.catalogue_media_id
            == CatalogueMediaItemPublication.catalogue_media_id,
            CatalogueItemMediaSelection.selection_fingerprint
            == CatalogueMediaItemPublication.selection_fingerprint,
            CatalogueItemMediaSelection.content_sha256
            == CatalogueMediaItemPublication.content_sha256,
            CatalogueItemMediaDecision.decision == "suitable",
            CatalogueItemMediaDecision.catalogue_item_id
            == CatalogueMediaItemPublication.catalogue_item_id,
            CatalogueItemMediaDecision.catalogue_media_id
            == CatalogueMediaItemPublication.catalogue_media_id,
            CatalogueItemMediaDecision.selection_fingerprint
            == CatalogueMediaItemPublication.selection_fingerprint,
            CatalogueItemMediaDecision.content_sha256
            == CatalogueMediaItemPublication.content_sha256,
            or_(
                CatalogueItemMediaSelection.superseded_at.is_not(None),
                CatalogueItemMediaDecision.superseded_at.is_(None),
            ),
        )
    )
    item_event_exists = (
        select(CatalogueMediaItemPublication.id)
        .where(
            CatalogueMediaItemPublication.catalogue_item_id
            == CatalogueMediaCohortPublicationItem.catalogue_item_id
        )
        .exists()
    )
    cohort_candidates = (
        select(
            literal("cohort").label("source"),
            CatalogueMediaCohortPublication.scope_kind.label("scope_kind"),
            CatalogueMediaCohortPublication.scope_key.label("scope_key"),
            CatalogueMediaCohortPublicationItem.catalogue_item_id.label("catalogue_item_id"),
            func.coalesce(CatalogueMedia.duplicate_of_id, CatalogueMedia.id).label(
                "canonical_media_id"
            ),
            literal(None).label("item_facts_fingerprint"),
            CatalogueMediaCohortPublicationItem.content_sha256.label("content_sha256"),
            literal(None).label("canonical_review_fingerprint"),
            literal(None).label("derivative_manifest_fingerprint"),
        )
        .join(
            CatalogueMediaCohortPublicationItem,
            CatalogueMediaCohortPublicationItem.publication_id
            == CatalogueMediaCohortPublication.id,
        )
        .join(
            CatalogueMedia,
            CatalogueMedia.id == CatalogueMediaCohortPublicationItem.catalogue_media_id,
        )
        .join(
            CatalogueItemMediaSelection,
            CatalogueItemMediaSelection.id == CatalogueMediaCohortPublicationItem.selection_id,
        )
        .join(
            CatalogueItemMediaDecision,
            CatalogueItemMediaDecision.id == CatalogueMediaCohortPublicationItem.decision_id,
        )
        .where(
            CatalogueMediaCohortPublication.revoked_at.is_(None),
            CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
            CatalogueMediaCohortPublicationItem.catalogue_item_id.in_(requested),
            ~item_event_exists,
            CatalogueMedia.content_sha256 == CatalogueMediaCohortPublicationItem.content_sha256,
            CatalogueItemMediaSelection.superseded_at.is_(None),
            CatalogueItemMediaSelection.catalogue_item_id
            == CatalogueMediaCohortPublicationItem.catalogue_item_id,
            CatalogueItemMediaSelection.catalogue_media_id
            == CatalogueMediaCohortPublicationItem.catalogue_media_id,
            CatalogueItemMediaSelection.selection_fingerprint
            == CatalogueMediaCohortPublicationItem.selection_fingerprint,
            CatalogueItemMediaSelection.content_sha256
            == CatalogueMediaCohortPublicationItem.content_sha256,
            CatalogueItemMediaDecision.superseded_at.is_(None),
            CatalogueItemMediaDecision.decision == "suitable",
            CatalogueItemMediaDecision.catalogue_item_id
            == CatalogueMediaCohortPublicationItem.catalogue_item_id,
            CatalogueItemMediaDecision.catalogue_media_id
            == CatalogueMediaCohortPublicationItem.catalogue_media_id,
            CatalogueItemMediaDecision.selection_fingerprint
            == CatalogueMediaCohortPublicationItem.selection_fingerprint,
            CatalogueItemMediaDecision.content_sha256
            == CatalogueMediaCohortPublicationItem.content_sha256,
        )
    )
    candidate_rows = (await session.execute(item_candidates.union_all(cohort_candidates))).all()
    if not candidate_rows:
        return {}

    item_rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer.editorial_state,
                CatalogueSeries.editorial_state,
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(
                CatalogueItem.id.in_(requested),
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
            )
        )
    ).all()
    current_items = {
        item.id: (item, manufacturer_state, series_state)
        for item, manufacturer_state, series_state in item_rows
    }
    group_keys = {
        scope_key
        for (
            source,
            scope_kind,
            scope_key,
            _item_id,
            _media_id,
            _facts,
            _checksum,
            _canonical_review,
            _derivatives,
        ) in candidate_rows
        if source == "cohort" and scope_kind == "presentation_group"
    }
    group_memberships: set[tuple[str, UUID]] = set()
    if group_keys:
        group_memberships = {
            (key, item_id)
            for key, item_id in (
                await session.execute(
                    select(
                        CataloguePresentationGroup.key,
                        CataloguePresentationGroupItem.catalogue_item_id,
                    )
                    .join(
                        CataloguePresentationGroupItem,
                        CataloguePresentationGroupItem.presentation_group_id
                        == CataloguePresentationGroup.id,
                    )
                    .where(
                        CataloguePresentationGroup.key.in_(group_keys),
                        CataloguePresentationGroup.editorial_state == "published",
                        CataloguePresentationGroupItem.catalogue_item_id.in_(requested),
                    )
                )
            ).all()
        }

    canonical_ids: dict[UUID, tuple[UUID, bytes, bytes | None, bytes | None]] = {}
    for (
        source,
        scope_kind,
        scope_key,
        item_id,
        media_id,
        facts_fingerprint,
        checksum,
        canonical_review,
        derivative_manifest,
    ) in candidate_rows:
        current = current_items.get(item_id)
        if current is None:
            continue
        item, manufacturer_state, series_state = current
        if manufacturer_state != "published":
            continue
        if source == "item":
            if (
                (item.series_id is not None and series_state != "published")
                or facts_fingerprint != item_facts_fingerprint(item)
                or checksum is None
            ):
                continue
            canonical_ids[item_id] = (
                media_id,
                checksum,
                canonical_review,
                derivative_manifest,
            )
            continue
        manufacturer_id = item.manufacturer_id
        series_id = item.series_id
        in_scope = (
            (scope_kind == "manufacturer" and scope_key == str(manufacturer_id))
            or (
                scope_kind == "series"
                and series_id is not None
                and series_state == "published"
                and scope_key == str(series_id)
            )
            or (
                scope_kind == "presentation_group"
                and (scope_key, item_id) in group_memberships
                and (series_id is None or series_state == "published")
            )
        )
        if in_scope and checksum is not None:
            canonical_ids[item_id] = (media_id, checksum, None, None)
    if not canonical_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogueMedia, CatalogueMediaDerivative)
            .join(
                CatalogueMediaDerivative,
                CatalogueMediaDerivative.catalogue_media_id == CatalogueMedia.id,
            )
            .where(
                CatalogueMedia.id.in_(
                    media_id
                    for media_id, _checksum, _review, _derivatives in canonical_ids.values()
                ),
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
            )
        )
    ).all()
    media_rows: dict[UUID, tuple[CatalogueMedia, list[CatalogueMediaDerivative]]] = {}
    for media, derivative in rows:
        media_rows.setdefault(media.id, (media, []))[1].append(derivative)
    result: dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]] = {}
    for item_id, (
        media_id,
        checksum,
        expected_review_fingerprint,
        expected_derivative_fingerprint,
    ) in canonical_ids.items():
        grouped = media_rows.get(media_id)
        if grouped is None:
            continue
        media, derivatives = grouped
        if (
            media.content_sha256 != checksum
            or not _publication_rights_complete(media)
            or media.review_fingerprint != review_fingerprint(media)
            or (
                expected_review_fingerprint is not None
                and media.review_fingerprint != expected_review_fingerprint
            )
            or (
                expected_derivative_fingerprint is not None
                and _derivative_manifest_fingerprint(derivatives) != expected_derivative_fingerprint
            )
        ):
            continue
        derivative = display_derivative(media, derivatives, derivative_kind, zoom_keys)
        if derivative is not None:
            result[item_id] = (media, derivative)
    return result
