"""Item-centric Catalogue illustration review and complete-cohort publication policy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media import PUBLIC_MEDIA_POLICY_VERSION, PUBLISHED_STATUS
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
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
)
from scale_model_collection.security import utcnow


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

    await session.execute(
        select(CatalogueItem.id).where(CatalogueItem.id == item_id).with_for_update()
    )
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


async def cohort_item_ids(
    session: AsyncSession, scope_kind: str, scope_key: str
) -> tuple[UUID, ...]:
    if scope_kind == "presentation_group":
        group = await session.scalar(
            select(CataloguePresentationGroup).where(
                CataloguePresentationGroup.key == scope_key,
                CataloguePresentationGroup.editorial_state == "published",
            )
        )
        if group is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")
        return tuple(
            await session.scalars(
                select(CataloguePresentationGroupItem.catalogue_item_id)
                .where(CataloguePresentationGroupItem.presentation_group_id == group.id)
                .order_by(CataloguePresentationGroupItem.ordinal)
            )
        )
    if scope_kind == "series":
        try:
            series_id = UUID(scope_key)
        except ValueError as exc:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN") from exc
        rows = (
            await session.scalars(
                select(CatalogueItem.id)
                .where(
                    CatalogueItem.series_id == series_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
                .order_by(CatalogueItem.id)
            )
        ).all()
        return tuple(rows)
    if scope_kind == "manufacturer":
        try:
            manufacturer_id = UUID(scope_key)
        except ValueError as exc:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN") from exc
        manufacturer = await session.scalar(
            select(CatalogueManufacturer.id).where(
                CatalogueManufacturer.id == manufacturer_id,
                CatalogueManufacturer.editorial_state == "published",
            )
        )
        if manufacturer is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")
        rows = (
            await session.scalars(
                select(CatalogueItem.id)
                .where(
                    CatalogueItem.manufacturer_id == manufacturer_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
                .order_by(CatalogueItem.display_order, CatalogueItem.id)
            )
        ).all()
        return tuple(rows)
    raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_KIND_INVALID")


async def cohort_readiness(
    session: AsyncSession, scope_kind: str, scope_key: str
) -> CohortReadiness:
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
    session: AsyncSession, *, scope_kind: str, scope_key: str, publisher_user_id: UUID
) -> CatalogueMediaCohortPublication:
    readiness = await cohort_readiness(session, scope_kind, scope_key)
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
        and active.readiness_fingerprint == readiness.fingerprint
        and active.item_count == len(readiness.item_ids)
    ):
        return active
    if active is not None:
        active.revoked_at = utcnow()
        active.revoked_by_user_id = publisher_user_id
        active.revocation_reason = "superseded by changed cohort readiness"
    row = CatalogueMediaCohortPublication(
        id=uuid4(),
        scope_kind=scope_kind,
        scope_key=scope_key,
        policy_version=PUBLIC_MEDIA_POLICY_VERSION,
        item_count=len(readiness.item_ids),
        readiness_fingerprint=readiness.fingerprint,
        published_by_user_id=publisher_user_id,
        published_at=utcnow(),
    )
    session.add(row)
    await session.flush()
    selections = await current_selections(session, list(readiness.item_ids))
    decisions = await active_decisions(session, list(readiness.item_ids))
    for ordinal, item_id in enumerate(readiness.item_ids, start=1):
        selection = selections[item_id]
        decision = decisions[item_id]
        persisted_selection = await session.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id == item_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
                CatalogueItemMediaSelection.selection_fingerprint == selection.fingerprint,
            )
        )
        if persisted_selection is None:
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
        session.add(
            CatalogueMediaCohortPublicationItem(
                publication_id=row.id,
                catalogue_item_id=item_id,
                catalogue_media_id=selection.media.id,
                decision_id=decision.id,
                selection_id=persisted_selection.id,
                ordinal=ordinal,
                content_sha256=selection.media.content_sha256,
                selection_fingerprint=selection.fingerprint,
            )
        )
    return row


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
) -> dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]]:
    requested = set(item_ids)
    if not requested:
        return {}
    publications = (
        await session.scalars(
            select(CatalogueMediaCohortPublication).where(
                CatalogueMediaCohortPublication.revoked_at.is_(None),
                CatalogueMediaCohortPublication.policy_version == PUBLIC_MEDIA_POLICY_VERSION,
            )
        )
    ).all()
    # The common fail-closed state has no active publication. Return after the single bounded
    # lookup instead of spending extra queries resolving Series/group membership for media that
    # cannot be public. This keeps downstream feed/Exchange projections within their query budget.
    if not publications:
        return {}
    publication_ids = [publication.id for publication in publications]
    snapshot_rows = (
        await session.execute(
            select(
                CatalogueMediaCohortPublicationItem.catalogue_item_id,
                CatalogueMediaCohortPublicationItem.decision_id,
                CatalogueMedia,
            )
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueMediaCohortPublicationItem.catalogue_media_id,
            )
            .where(
                CatalogueMediaCohortPublicationItem.publication_id.in_(publication_ids),
                CatalogueMediaCohortPublicationItem.catalogue_item_id.in_(requested),
                CatalogueMedia.content_sha256 == CatalogueMediaCohortPublicationItem.content_sha256,
            )
        )
    ).all()
    decisions = await active_decisions(session, list(requested))
    canonical_ids: dict[UUID, UUID] = {}
    for item_id, snapshot_decision_id, media in snapshot_rows:
        active = decisions.get(item_id)
        # The immutable snapshot preserves exactly what was published, but an image-significant
        # metadata edit retires the active suitability decision. Fail closed until that exact
        # item/media relationship is reviewed and explicitly published again; otherwise the old
        # bytes could be shown beside newly changed prototype or colour facts.
        if active is None or active.id != snapshot_decision_id or active.decision != "suitable":
            continue
        canonical_ids[item_id] = media.duplicate_of_id or media.id
    if not canonical_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogueMedia, CatalogueMediaDerivative)
            .join(
                CatalogueMediaDerivative,
                (CatalogueMediaDerivative.catalogue_media_id == CatalogueMedia.id)
                & (CatalogueMediaDerivative.kind == derivative_kind),
            )
            .where(
                CatalogueMedia.id.in_(canonical_ids.values()),
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
            )
        )
    ).all()
    by_media = {media.id: (media, derivative) for media, derivative in rows}
    return {
        item_id: by_media[media_id]
        for item_id, media_id in canonical_ids.items()
        if media_id in by_media
    }
