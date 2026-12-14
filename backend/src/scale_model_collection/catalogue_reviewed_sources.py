"""Current, enabled evidence snapshots for public historical Catalogue projections."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CatalogueIngestionBatch,
    CatalogueSource,
    CatalogueSourceRecord,
)


def source_record_is_current(record: CatalogueSourceRecord) -> bool:
    # Lazy import keeps ingestion's existing dependency graph acyclic.
    from scale_model_collection.catalogue_ingestion import sha256_json

    return bool(
        record.status in {"approved", "applied"}
        and record.reviewed_at is not None
        and record.reviewed_candidate_sha256 == record.candidate_sha256
        and record.candidate_sha256 == sha256_json(record.candidate_json)
    )


async def public_reviewed_sources(
    session: AsyncSession,
    *,
    record_ids: set[UUID] | None = None,
    item_ids: set[UUID] | None = None,
) -> dict[UUID, CatalogueSourceRecord]:
    """Never project disabled sources, failed batches, held facts or stale review hashes."""
    if record_ids == set() or item_ids == set():
        return {}
    statement = (
        select(CatalogueSourceRecord)
        .join(CatalogueSource, CatalogueSource.id == CatalogueSourceRecord.source_id)
        .join(
            CatalogueIngestionBatch,
            (CatalogueIngestionBatch.id == CatalogueSourceRecord.batch_id)
            & (CatalogueIngestionBatch.source_id == CatalogueSourceRecord.source_id),
        )
        .where(
            CatalogueSource.enabled.is_(True),
            CatalogueIngestionBatch.status.in_(("review_ready", "closed")),
            CatalogueSourceRecord.status.in_(("approved", "applied")),
            CatalogueSourceRecord.reviewed_at.is_not(None),
            CatalogueSourceRecord.reviewed_candidate_sha256
            == CatalogueSourceRecord.candidate_sha256,
        )
        .execution_options(populate_existing=True)
    )
    if record_ids is not None:
        statement = statement.where(CatalogueSourceRecord.id.in_(record_ids))
    if item_ids is not None:
        statement = statement.where(CatalogueSourceRecord.target_catalogue_item_id.in_(item_ids))
    return {
        row.id: row for row in await session.scalars(statement) if source_record_is_current(row)
    }
