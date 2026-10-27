"""Item-centric Catalogue illustration review and complete-cohort publication policy."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import or_, select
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
    CatalogueSeries,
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
    session: AsyncSession,
    scope_kind: str,
    scope_key: str,
    *,
    lock_for_publication: bool = False,
) -> tuple[UUID, ...]:
    async def _lock_items(item_ids: tuple[UUID, ...]) -> None:
        if not lock_for_publication or not item_ids:
            return
        # Every workflow that can change item membership or the authoritative selection locks the
        # CatalogueItem. UUID order gives overlapping scopes one lock order and avoids a global
        # publication lock.
        await session.execute(
            select(CatalogueItem.id)
            .where(CatalogueItem.id.in_(item_ids))
            .order_by(CatalogueItem.id)
            .with_for_update()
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
        if lock_for_publication:
            statement = statement.with_for_update()
        group = await session.scalar(statement)
        if group is None:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN")
        item_ids = await _presentation_group_ids(group.id)
        await _lock_items(item_ids)
        # Re-read after item locks. The locked group row prevents membership phantoms through its
        # FK, while this second read observes any item transaction that committed before our lock.
        return await _presentation_group_ids(group.id) if lock_for_publication else item_ids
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
        if lock_for_publication:
            series_statement = series_statement.with_for_update()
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
        await _lock_items(item_ids)
        return await _series_ids() if lock_for_publication else item_ids
    if scope_kind == "manufacturer":
        try:
            manufacturer_id = UUID(scope_key)
        except ValueError as exc:
            raise CatalogueIllustrationReviewError("CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN") from exc
        manufacturer_statement = select(CatalogueManufacturer.id).where(
            CatalogueManufacturer.id == manufacturer_id,
            CatalogueManufacturer.editorial_state == "published",
        )
        if lock_for_publication:
            manufacturer_statement = manufacturer_statement.with_for_update()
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
        await _lock_items(item_ids)
        return await _manufacturer_ids() if lock_for_publication else item_ids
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
) -> dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]]:
    requested = set(item_ids)
    if not requested:
        return {}
    snapshot_rows = (
        await session.execute(
            select(
                CatalogueMediaCohortPublication.scope_kind,
                CatalogueMediaCohortPublication.scope_key,
                CatalogueMediaCohortPublicationItem.catalogue_item_id,
                CatalogueMedia,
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
    ).all()
    # The common fail-closed state has no matching active snapshot. Keep this one-query path cheap.
    if not snapshot_rows:
        return {}

    item_rows = (
        await session.execute(
            select(
                CatalogueItem.id,
                CatalogueItem.manufacturer_id,
                CatalogueItem.series_id,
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
        item_id: (manufacturer_id, series_id, manufacturer_state, series_state)
        for item_id, manufacturer_id, series_id, manufacturer_state, series_state in item_rows
    }
    group_keys = {
        scope_key
        for scope_kind, scope_key, _item_id, _media in snapshot_rows
        if scope_kind == "presentation_group"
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

    canonical_ids: dict[UUID, tuple[UUID, bytes]] = {}
    for scope_kind, scope_key, item_id, media in snapshot_rows:
        current = current_items.get(item_id)
        if current is None:
            continue
        manufacturer_id, series_id, manufacturer_state, series_state = current
        if manufacturer_state != "published":
            continue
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
        if in_scope and media.content_sha256 is not None:
            canonical_ids[item_id] = (
                media.duplicate_of_id or media.id,
                media.content_sha256,
            )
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
                CatalogueMedia.id.in_(media_id for media_id, _checksum in canonical_ids.values()),
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
            )
        )
    ).all()
    by_media = {media.id: (media, derivative) for media, derivative in rows}
    return {
        item_id: by_media[media_id]
        for item_id, (media_id, checksum) in canonical_ids.items()
        if media_id in by_media and by_media[media_id][0].content_sha256 == checksum
    }
