"""Bounded Russian display-title reconciliation without changing source Catalogue facts."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_display_names import normalized_russian_catalogue_name
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CatalogueItem

APPLY_CONFIRMATION = "APPLY_CATALOGUE_RU_DISPLAY_NAMES_V1"


@dataclass(frozen=True, slots=True)
class CatalogueDisplayNameReconciliationResult:
    applied: bool
    active_item_count: int
    projected_count: int
    unchanged_count: int
    already_matching_count: int
    updated_count: int


async def reconcile_catalogue_display_names(
    session: AsyncSession,
    *,
    apply: bool,
    operator_ref: str,
) -> CatalogueDisplayNameReconciliationResult:
    statement = (
        select(CatalogueItem)
        .where(CatalogueItem.merged_into_id.is_(None))
        .order_by(CatalogueItem.id)
    )
    if apply:
        statement = statement.with_for_update()
    items = list(await session.scalars(statement))
    projected = unchanged = matching = updated = 0
    for item in items:
        display, normalized = normalized_russian_catalogue_name(item.name)
        if display == item.name:
            unchanged += 1
        else:
            projected += 1
        if item.display_name_ru == display and item.normalized_display_name_ru == normalized:
            matching += 1
            continue
        if not apply:
            continue
        before = item.display_name_ru
        item.display_name_ru = display
        item.normalized_display_name_ru = normalized
        session.add(
            AuditEvent(
                actor_user_id=None,
                target_user_id=None,
                action="catalogue.display_name_ru_reconciled",
                resource_type="catalogue_item",
                resource_id=item.id,
                request_id="catalogue-display-names-v1",
                metadata_json={
                    "before": before,
                    "after": display,
                    "canonical_name": item.name,
                    "operator_ref": operator_ref,
                    "source": "reviewed-domestic-vocabulary-v1",
                },
            )
        )
        updated += 1
    if apply:
        await session.flush()
    return CatalogueDisplayNameReconciliationResult(
        applied=apply,
        active_item_count=len(items),
        projected_count=projected,
        unchanged_count=unchanged,
        already_matching_count=matching,
        updated_count=updated,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-catalogue-display-names")
    parser.add_argument("--operator-ref", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.apply and args.confirm != APPLY_CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm {APPLY_CONFIRMATION}")
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session, session.begin():
            result = await reconcile_catalogue_display_names(
                session,
                apply=args.apply,
                operator_ref=args.operator_ref,
            )
        print(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
