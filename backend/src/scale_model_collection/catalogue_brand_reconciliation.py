"""Bounded, idempotent reconciliation of confirmed Catalogue prototype marques."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_brand_resolution import infer_catalogue_brand
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueBrand,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueSource,
)

APPLY_CONFIRMATION = "APPLY_CATALOGUE_BRANDS_V1"


@dataclass(frozen=True, slots=True)
class CatalogueBrandReconciliationEntry:
    catalogue_item_id: UUID
    catalogue_item_name: str
    brand_name: str | None
    resolution_rule: str | None
    status: str


@dataclass(frozen=True, slots=True)
class CatalogueBrandReconciliationResult:
    applied: bool
    active_item_count: int
    resolved_item_count: int
    unresolved_item_count: int
    already_matching_count: int
    pending_count: int
    updated_count: int
    conflicting_count: int
    entries: tuple[CatalogueBrandReconciliationEntry, ...]


async def reconcile_catalogue_brands(
    session: AsyncSession,
    *,
    apply: bool,
    operator_ref: str,
) -> CatalogueBrandReconciliationResult:
    """Assign only prototype marques stated unambiguously in current identity fields.

    Existing non-null assignments are never overwritten. Every applied assignment receives an
    audit event containing the deterministic rule and operator reference.
    """

    statement = (
        select(CatalogueItem, CatalogueBrand)
        .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
        .where(CatalogueItem.merged_into_id.is_(None))
        .order_by(CatalogueItem.id)
    )
    if apply:
        statement = statement.with_for_update(of=CatalogueItem)
    rows = (await session.execute(statement)).all()
    source_rows = (
        await session.execute(
            select(
                CatalogueItemSourceLink.catalogue_item_id,
                CatalogueSource.source_key,
                CatalogueItemSourceLink.source_record_key,
            )
            .join(CatalogueSource, CatalogueSource.id == CatalogueItemSourceLink.source_id)
            .order_by(
                CatalogueItemSourceLink.catalogue_item_id,
                CatalogueSource.source_key,
                CatalogueItemSourceLink.source_record_key,
            )
        )
    ).all()
    sources_by_item: dict[UUID, list[tuple[str, str]]] = {}
    for item_id, source_key, source_record_key in source_rows:
        sources_by_item.setdefault(item_id, []).append((source_key, source_record_key))
    mutation = CatalogueMutationService(session)
    entries: list[CatalogueBrandReconciliationEntry] = []
    resolved = unresolved = already_matching = pending = updated = conflicting = 0

    for item, current_brand in rows:
        resolutions = [infer_catalogue_brand(item.name, item.prototype_model)]
        resolutions.extend(
            infer_catalogue_brand(
                item.name,
                item.prototype_model,
                source_key=source_key,
                source_record_key=source_record_key,
            )
            for source_key, source_record_key in sources_by_item.get(item.id, [])
        )
        resolved_by_name = {
            resolution.name.casefold(): resolution
            for resolution in resolutions
            if resolution is not None
        }
        if len(resolved_by_name) > 1:
            conflicting += 1
            entries.append(
                CatalogueBrandReconciliationEntry(
                    catalogue_item_id=item.id,
                    catalogue_item_name=item.name,
                    brand_name=None,
                    resolution_rule=None,
                    status="source_conflict_preserved",
                )
            )
            continue
        resolution = next(iter(resolved_by_name.values()), None)
        if resolution is None:
            unresolved += 1
            entries.append(
                CatalogueBrandReconciliationEntry(
                    catalogue_item_id=item.id,
                    catalogue_item_name=item.name,
                    brand_name=current_brand.name if current_brand else None,
                    resolution_rule=None,
                    status="unresolved" if current_brand is None else "existing_unverified",
                )
            )
            continue
        resolved += 1
        if current_brand is not None:
            if current_brand.name.casefold() == resolution.name.casefold():
                already_matching += 1
                status = "already_matching"
            else:
                conflicting += 1
                status = "conflict_preserved"
            entries.append(
                CatalogueBrandReconciliationEntry(
                    catalogue_item_id=item.id,
                    catalogue_item_name=item.name,
                    brand_name=resolution.name,
                    resolution_rule=resolution.rule,
                    status=status,
                )
            )
            continue

        pending += 1
        status = "pending"
        if apply:
            brand = await mutation.resolve_or_create_brand(resolution.name)
            item.brand_id = brand.id
            session.add(
                AuditEvent(
                    actor_user_id=None,
                    target_user_id=None,
                    action="catalogue.brand_reconciled",
                    resource_type="catalogue_item",
                    resource_id=item.id,
                    request_id="catalogue-brand-reconciliation-v1",
                    metadata_json={
                        "brand_name": resolution.name,
                        "operator_ref": operator_ref,
                        "resolution_rule": resolution.rule,
                        "source": "deterministic-catalogue-identity-v1",
                    },
                )
            )
            updated += 1
            status = "updated"
        entries.append(
            CatalogueBrandReconciliationEntry(
                catalogue_item_id=item.id,
                catalogue_item_name=item.name,
                brand_name=resolution.name,
                resolution_rule=resolution.rule,
                status=status,
            )
        )

    if apply:
        await session.flush()
    return CatalogueBrandReconciliationResult(
        applied=apply,
        active_item_count=len(rows),
        resolved_item_count=resolved,
        unresolved_item_count=unresolved,
        already_matching_count=already_matching,
        pending_count=pending,
        updated_count=updated,
        conflicting_count=conflicting,
        entries=tuple(entries),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-catalogue-brands")
    parser.add_argument("--operator-ref", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    parser.add_argument("--include-entries", action="store_true")
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.apply and args.confirm != APPLY_CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm {APPLY_CONFIRMATION}")
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session, session.begin():
            result = await reconcile_catalogue_brands(
                session,
                apply=args.apply,
                operator_ref=args.operator_ref,
            )
        payload = asdict(result)
        if not args.include_entries:
            payload.pop("entries", None)
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
