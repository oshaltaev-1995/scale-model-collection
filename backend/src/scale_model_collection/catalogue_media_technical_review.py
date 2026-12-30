"""Recheck ordinary Catalogue media without granting selection or publication."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.auth import audit
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    RightsDeclaration,
    catalogue_media_keys,
    review_fingerprint,
    validate_rights,
)
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaStatus,
)
from scale_model_collection.r7_models import R7CandidateRegistrationOperation
from scale_model_collection.r7_review import R7ReviewError, assert_fresh_r7_user_authority
from scale_model_collection.storage import ObjectStorage, StorageNotFound

_RECHECKABLE = {CatalogueMediaStatus.PENDING_REVIEW, CatalogueMediaStatus.APPROVED}


@dataclass(frozen=True)
class TechnicalReview:
    stale: bool
    fingerprint: bytes | None


def _members(row: CatalogueMedia, canonical: CatalogueMedia | None) -> list[CatalogueMedia]:
    if row.processing_status not in _RECHECKABLE or row.content_sha256 is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_READY")
    if row.duplicate_of_id is None:
        return [row]
    if (
        row.processing_status != CatalogueMediaStatus.APPROVED
        or canonical is None
        or canonical.id != row.duplicate_of_id
        or canonical.duplicate_of_id is not None
        or canonical.processing_status != CatalogueMediaStatus.APPROVED
        or canonical.content_sha256 != row.content_sha256
    ):
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_READY")
    return [row, canonical]


async def _assert_non_r7(session: AsyncSession, members: list[CatalogueMedia]) -> None:
    if await session.scalar(
        select(R7CandidateRegistrationOperation.id)
        .where(R7CandidateRegistrationOperation.catalogue_media_id.in_(row.id for row in members))
        .limit(1)
    ):
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_R7_REQUIRED")


def _review_snapshot(
    members: list[CatalogueMedia], items: dict[UUID, CatalogueItem]
) -> TechnicalReview:
    stale = False
    evidence = []
    for row in members:
        item = items.get(row.catalogue_item_id)
        if item is None or item.merged_into_id is not None or item.editorial_state == "deleted":
            raise CatalogueMediaError("CATALOGUE_MEDIA_ITEM_NOT_FOUND")
        current = review_fingerprint(row)
        stale |= row.review_fingerprint != current
        evidence.append(
            {
                "item_facts": item_facts_fingerprint(item).hex(),
                "review": current.hex(),
                "rights_declared_at": (
                    row.rights_declared_at.isoformat() if row.rights_declared_at else None
                ),
                "status": row.processing_status,
            }
        )
    # The token describes current facts, rather than the stale value it replaces. The exact
    # same request becomes an idempotent no-op after success and fails if facts change again.
    fingerprint = hashlib.sha256(
        json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    return TechnicalReview(stale=stale, fingerprint=fingerprint)


async def technical_review(session: AsyncSession, row: CatalogueMedia) -> TechnicalReview | None:
    if row.processing_status not in _RECHECKABLE:
        return None
    canonical = (
        await session.get(CatalogueMedia, row.duplicate_of_id) if row.duplicate_of_id else None
    )
    try:
        members = _members(row, canonical)
        items = {
            item.id: item
            for item in await session.scalars(
                select(CatalogueItem).where(
                    CatalogueItem.id.in_(media.catalogue_item_id for media in members)
                )
            )
        }
        snapshot = _review_snapshot(members, items)
        if snapshot.stale:
            try:
                await _assert_non_r7(session, members)
            except CatalogueMediaError:
                # The existing R7 moderation context is the only recovery boundary.
                return TechnicalReview(stale=True, fingerprint=None)
        return snapshot
    except CatalogueMediaError:
        return None


async def _assert_wont_restore_publication(
    session: AsyncSession, row: CatalogueMedia, new_fingerprint: bytes
) -> None:
    checkpoint = CatalogueMediaItemPublication
    successor = aliased(CatalogueMediaItemPublication)
    source = aliased(CatalogueMedia)
    latest_published = (
        select(checkpoint.id)
        .join(source, source.id == checkpoint.catalogue_media_id)
        .where(
            checkpoint.event_type == "published",
            ~(
                select(successor.id)
                .where(
                    successor.catalogue_item_id == checkpoint.catalogue_item_id,
                    successor.event_number > checkpoint.event_number,
                )
                .exists()
            ),
            ((source.id == row.id) & (checkpoint.media_review_fingerprint == new_fingerprint))
            | (
                (func.coalesce(source.duplicate_of_id, source.id) == row.id)
                & (checkpoint.canonical_review_fingerprint == new_fingerprint)
            ),
        )
        .limit(1)
    )
    cohort = (
        select(CatalogueMediaCohortPublicationItem.publication_id)
        .join(
            CatalogueMediaCohortPublication,
            CatalogueMediaCohortPublication.id
            == CatalogueMediaCohortPublicationItem.publication_id,
        )
        .join(source, source.id == CatalogueMediaCohortPublicationItem.catalogue_media_id)
        .where(
            CatalogueMediaCohortPublication.revoked_at.is_(None),
            func.coalesce(source.duplicate_of_id, source.id) == row.id,
        )
        .limit(1)
    )
    if await session.scalar(latest_published) or await session.scalar(cohort):
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_PUBLICATION_CONFLICT")


async def _exact_object(
    storage: ObjectStorage, *, key: str, expected_size: int, media_type: str, maximum: int
) -> bytes:
    if not 0 < expected_size <= maximum:
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
    head = await storage.head(key=key)
    if head.byte_size != expected_size or (
        head.content_type and head.content_type.lower() != media_type.lower()
    ):
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
    body = await storage.get(key=key)
    if len(body) != expected_size:
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
    return body


async def _verify_files(
    session: AsyncSession, *, row: CatalogueMedia, storage: ObjectStorage, settings: Settings
) -> dict[str, str]:
    if row.rights_declared_at is None or not row.rights_declaration_version:
        raise CatalogueMediaError("CATALOGUE_MEDIA_RIGHTS_CONFIRMATION_REQUIRED")
    validate_rights(
        RightsDeclaration(
            rights_basis=row.rights_basis or "",
            confirmed=row.rights_confirmed,
            source_url=row.source_url,
            licence_name=row.licence_name,
            licence_url=row.licence_url,
            permission_reference=row.permission_reference,
            evidence_note=row.evidence_note,
            attribution_required=row.attribution_required,
            public_attribution=row.public_attribution,
            caption=row.caption,
        )
    )
    if (row.content_kind == "prototype_illustration") != (row.rights_basis == "generated"):
        raise CatalogueMediaError("CATALOGUE_MEDIA_CONTENT_RIGHTS_MISMATCH")
    _quarantine, original_key, derivative_keys = catalogue_media_keys(row.id, row.id)
    if (
        row.original_storage_key != original_key
        or row.objects_deleted_at is not None
        or row.detected_media_type is None
        or row.byte_size is None
    ):
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
    try:
        body = await _exact_object(
            storage,
            key=original_key,
            expected_size=row.byte_size,
            media_type=row.detected_media_type,
            maximum=settings.media_max_input_bytes,
        )
        checksum = hashlib.sha256(body).digest()
        if checksum != row.content_sha256:
            raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
        processed = await asyncio.to_thread(
            process_image,
            body,
            row.declared_media_type,
            settings,
            catalogue_illustration=row.content_kind == "prototype_illustration",
        )
        if (processed.width, processed.height, processed.detected_media_type) != (
            row.width,
            row.height,
            row.detected_media_type,
        ):
            raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
        derivatives = {
            derivative.kind: derivative
            for derivative in await session.scalars(
                select(CatalogueMediaDerivative)
                .where(CatalogueMediaDerivative.catalogue_media_id == row.id)
                .order_by(CatalogueMediaDerivative.id)
                .with_for_update(nowait=True)
            )
        }
        if set(derivatives) != set(derivative_keys):
            raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
        # Existing manual illustrations were rendered with the standard settings
        # before the first watermarked catalogue release. Reproduce one complete
        # set only. The original, all metadata and every byte must still match.
        if (
            row.content_kind == "prototype_illustration"
            and all(d.created_at < datetime(2026, 12, 30, tzinfo=UTC) for d in derivatives.values())
            and any(derivatives[g.kind].byte_size != len(g.body) for g in processed.derivatives)
        ):
            processed = await asyncio.to_thread(
                process_image, body, row.declared_media_type, settings
            )
        hashes = {"original": checksum.hex()}
        for generated in processed.derivatives:
            stored = derivatives[generated.kind]
            if stored.storage_key != derivative_keys[generated.kind] or (
                stored.width,
                stored.height,
                stored.media_type,
                stored.byte_size,
            ) != (
                generated.width,
                generated.height,
                generated.media_type,
                len(generated.body),
            ):
                raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
            actual = await _exact_object(
                storage,
                key=stored.storage_key,
                expected_size=stored.byte_size,
                media_type=stored.media_type,
                maximum=len(generated.body),
            )
            if actual != generated.body:
                raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH")
            hashes[generated.kind] = hashlib.sha256(actual).hexdigest()
    except (ImageRejected, StorageNotFound) as exc:
        raise CatalogueMediaError("CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH") from exc
    return hashes


async def recheck_technical_review(
    session: AsyncSession,
    *,
    storage: ObjectStorage,
    settings: Settings,
    media_id: UUID,
    expected_fingerprint: bytes,
    owner_id: UUID,
    request_id: str | None,
) -> CatalogueMedia:
    try:
        await assert_fresh_r7_user_authority(session, user_id=owner_id, authority="owner")
    except R7ReviewError as exc:
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_FORBIDDEN") from exc
    initial = await session.get(CatalogueMedia, media_id)
    if initial is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FOUND")
    canonical = (
        await session.get(CatalogueMedia, initial.duplicate_of_id)
        if initial.duplicate_of_id
        else None
    )
    initial_members = _members(initial, canonical)
    item_ids = {member.catalogue_item_id for member in initial_members}
    # The merge/processor order is item -> media. Legacy moderation sometimes takes media first;
    # nowait bounds any conflict and rolls the recheck back instead of deadlocking with it.
    items = {
        item.id: item
        for item in await session.scalars(
            select(CatalogueItem)
            .where(CatalogueItem.id.in_(item_ids))
            .order_by(CatalogueItem.id)
            .with_for_update(nowait=True)
        )
    }
    locked = {
        member.id: member
        for member in await session.scalars(
            select(CatalogueMedia)
            .where(CatalogueMedia.id.in_(member.id for member in initial_members))
            .order_by(CatalogueMedia.id)
            .with_for_update(nowait=True)
            .execution_options(populate_existing=True)
        )
    }
    row = locked.get(media_id)
    if row is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FOUND")
    members = _members(row, locked.get(row.duplicate_of_id) if row.duplicate_of_id else None)
    await _assert_non_r7(session, members)
    snapshot = _review_snapshot(members, items)
    if snapshot.fingerprint != expected_fingerprint:
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE")
    for member in members:
        current = review_fingerprint(member)
        if member.review_fingerprint != current:
            await _assert_wont_restore_publication(session, member, current)
    for member in members:
        current = review_fingerprint(member)
        hashes = await _verify_files(session, row=member, storage=storage, settings=settings)
        if member.review_fingerprint == current:
            continue
        previous = member.review_fingerprint
        member.review_fingerprint = current
        audit(
            session,
            action="catalogue_media.technical_rechecked",
            target_user_id=member.submitter_user_id,
            resource_type="catalogue_media",
            resource_id=member.id,
            actor_user_id=owner_id,
            request_id=request_id,
            metadata={
                "catalogue_item_id": str(member.catalogue_item_id),
                "requested_media_id": str(media_id),
                "previous_review_fingerprint": previous.hex() if previous else None,
                "current_review_fingerprint": current.hex(),
                "item_facts_fingerprint": item_facts_fingerprint(
                    items[member.catalogue_item_id]
                ).hex(),
                "object_sha256": hashes,
            },
        )
    return row
