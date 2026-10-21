"""Bounded, evidence-recorded corrections for reviewed Russian Catalogue titles."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CatalogueItem

APPLY_CONFIRMATION = "APPLY_CATALOGUE_EDITORIAL_TITLES_V1"


@dataclass(frozen=True, slots=True)
class EditorialTitleCorrection:
    item_id: UUID
    expected_current: str
    corrected: str
    evidence_url: str


CORRECTIONS = (
    EditorialTitleCorrection(
        UUID("245ffac2-6320-45af-a9c5-535d692edfc8"),
        'ГАЗ-12 "ZIM" (1950 -1959)',
        "ГАЗ-12 «ЗИМ» (1950–1959)",
        "https://auto.mosfilm.ru/auto/legkovye-avtomobili-proizvodstva-rossii-i-sssr/legkovoy-avtomobil-gaz-12-zim-1949-1960-g-g-/",
    ),
    EditorialTitleCorrection(
        UUID("2267f98c-6e3a-4e0c-85b5-b94cb143d6ef"),
        "Москвич-423N (1957-1963)",
        "Москвич-423Н (1957–1963)",
        "https://www.zr.ru/content/articles/482832-moskvich-423n_pravo_na_otdyh/",
    ),
    EditorialTitleCorrection(
        UUID("6c7b1e9d-fe7f-4b90-b1aa-0aa83a44466e"),
        "УАЗ-469B (1972-1985)",
        "УАЗ-469Б (1972–1985)",
        "https://www.uaz.ru/blog/press/history-of-uaz",
    ),
    EditorialTitleCorrection(
        UUID("e1edfcdd-0417-4c4b-ab79-3a7093bade3c"),
        'ВАЗ-2102 "Жигули" (197 -1985)',
        "ВАЗ-2102 «Жигули» (1971–1985)",
        "https://ladahistory.com/14-17_04_2023_ogis",
    ),
)


@dataclass(frozen=True, slots=True)
class EditorialTitleResult:
    applied: bool
    reviewed_count: int
    updated_count: int
    already_matching_count: int
    conflict_count: int


async def reconcile_editorial_titles(
    session: AsyncSession, *, apply: bool, operator_ref: str
) -> EditorialTitleResult:
    updated = matching = conflicts = 0
    for correction in CORRECTIONS:
        statement = select(CatalogueItem).where(CatalogueItem.id == correction.item_id)
        if apply:
            statement = statement.with_for_update()
        item = await session.scalar(statement)
        if item is None:
            conflicts += 1
            continue
        if item.display_name_ru == correction.corrected:
            matching += 1
            continue
        if item.display_name_ru != correction.expected_current:
            conflicts += 1
            continue
        if not apply:
            updated += 1
            continue
        before = item.display_name_ru
        item.display_name_ru = correction.corrected
        item.normalized_display_name_ru = normalize_catalogue_name(correction.corrected)[1]
        session.add(
            AuditEvent(
                actor_user_id=None,
                target_user_id=None,
                action="catalogue.editorial_title_ru_reconciled",
                resource_type="catalogue_item",
                resource_id=item.id,
                request_id="catalogue-editorial-titles-v1",
                metadata_json={
                    "before": before,
                    "after": correction.corrected,
                    "canonical_name": item.name,
                    "evidence_url": correction.evidence_url,
                    "operator_ref": operator_ref,
                },
            )
        )
        updated += 1
    if apply:
        await session.flush()
    return EditorialTitleResult(
        applied=apply,
        reviewed_count=len(CORRECTIONS),
        updated_count=updated,
        already_matching_count=matching,
        conflict_count=conflicts,
    )


async def _run(args: argparse.Namespace) -> int:
    if args.apply and args.confirm != APPLY_CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm {APPLY_CONFIRMATION}")
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session, session.begin():
            result = await reconcile_editorial_titles(
                session, apply=args.apply, operator_ref=args.operator_ref
            )
        print(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
        return 0 if result.conflict_count == 0 else 2
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="smc-catalogue-editorial-titles")
    parser.add_argument("--operator-ref", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    raise SystemExit(asyncio.run(_run(parser.parse_args())))


if __name__ == "__main__":
    main()
