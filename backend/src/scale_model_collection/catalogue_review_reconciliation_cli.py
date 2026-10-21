"""Bounded, checksum-pinned migration into the item-centric illustration review model."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import cast
from uuid import UUID

from sqlalchemy import select

from scale_model_collection.catalogue_media_review import (
    active_decisions,
    current_selections,
    set_item_decision,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueItem, User

DEFAULT_REPOSITORY = Path(__file__).resolve().parents[3]
DEFAULT_SARATOV = (
    DEFAULT_REPOSITORY / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json"
)
DEFAULT_CROSS_SERIES = (
    DEFAULT_REPOSITORY / "reference/catalogue/saratov-owner-approved-reconciliation-v1.json"
)
CONFIRMATION = "RECONCILE 52 SARATOV AND 12 CROSS SERIES"


def _existing_decision_record(
    *, item_id: UUID, decision: str, decision_source: str
) -> tuple[dict[str, str], bool]:
    """Describe an immutable existing decision and whether it conflicts with the manifest."""

    record = {
        "item_id": str(item_id),
        "decision": decision,
        "decision_source": decision_source,
    }
    return record, decision != "suitable" or decision_source != "historical_manifest"


def _load(path: Path) -> dict[str, object]:
    return cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))


def _targets(saratov: dict[str, object], cross: dict[str, object]) -> list[dict[str, str]]:
    saratov_relationships = saratov.get("relationships")
    cross_relationships = cross.get("relationships")
    if not isinstance(saratov_relationships, list) or len(saratov_relationships) != 52:
        raise ValueError("expected exactly 52 Saratov relationships")
    if not isinstance(cross_relationships, list) or len(cross_relationships) != 12:
        raise ValueError("expected exactly 12 cross-series relationships")
    targets: list[dict[str, str]] = []
    for relationship in saratov_relationships:
        releases = relationship["releases"]
        asset = relationship["selected_asset"]
        targets.append(
            {
                "item_id": releases[0]["catalogue_item_id"],
                "checksum": asset["sha256"],
                "source_ref": f"saratov:{relationship['key']}",
                "scope": "saratov",
            }
        )
    for relationship in cross_relationships:
        releases = relationship["releases"]
        asset = relationship["selected_asset"]
        if len(releases) < 2:
            raise ValueError(f"missing cross-series destination for {relationship['key']}")
        targets.append(
            {
                "item_id": releases[1]["catalogue_item_id"],
                "checksum": asset["sha256"],
                "source_ref": f"cross-series:{relationship['key']}",
                "scope": "cross_series",
            }
        )
    if len({target["item_id"] for target in targets}) != 64:
        raise ValueError("manifest targets are not 64 unique Catalogue releases")
    return targets


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-catalogue-review-reconcile")
    parser.add_argument("--saratov-manifest", type=Path, default=DEFAULT_SARATOV)
    parser.add_argument("--cross-series-manifest", type=Path, default=DEFAULT_CROSS_SERIES)
    parser.add_argument("--reviewer", type=UUID, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.apply and args.confirm != CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm '{CONFIRMATION}'")
    targets = _targets(_load(args.saratov_manifest), _load(args.cross_series_manifest))
    database = Database(get_settings().database_url.get_secret_value())
    report: dict[str, object] = {"apply": args.apply, "targets": len(targets)}
    try:
        async with database.sessions() as session:
            reviewer = await session.scalar(select(User).where(User.id == args.reviewer))
            if reviewer is None or not reviewer.is_owner_admin:
                raise RuntimeError("reviewer must be an existing Owner/Admin")
            ids = [UUID(target["item_id"]) for target in targets]
            selections = await current_selections(session, ids)
            decisions = await active_decisions(session, ids)
            item_versions: dict[UUID, int] = {
                item_id: lock_version
                for item_id, lock_version in (
                    await session.execute(
                        select(CatalogueItem.id, CatalogueItem.lock_version).where(
                            CatalogueItem.id.in_(ids)
                        )
                    )
                ).all()
            }
            matched: list[dict[str, str]] = []
            mismatched: list[dict[str, str | None]] = []
            for target in targets:
                item_id = UUID(target["item_id"])
                selection = selections.get(item_id)
                actual = (
                    selection.media.content_sha256.hex()
                    if selection and selection.media.content_sha256 is not None
                    else None
                )
                if selection is None or actual != target["checksum"]:
                    mismatched.append(
                        {"item_id": str(item_id), "expected": target["checksum"], "actual": actual}
                    )
                    continue
                matched.append(target)
            report.update({"matched": len(matched), "mismatched": mismatched})
            if mismatched:
                await session.rollback()
                print(json.dumps(report, sort_keys=True))
                return 2
            if not args.apply:
                await session.rollback()
                print(json.dumps(report, sort_keys=True))
                return 0
            missing_decisions: list[dict[str, str]] = []
            preserved_decisions: list[dict[str, str]] = []
            conflicts: list[dict[str, str]] = []
            for target in matched:
                item_id = UUID(target["item_id"])
                selection = selections[item_id]
                active = decisions.get(item_id)
                if active is not None:
                    record, is_conflict = _existing_decision_record(
                        item_id=item_id,
                        decision=active.decision,
                        decision_source=active.decision_source,
                    )
                    preserved_decisions.append(record)
                    if is_conflict:
                        conflicts.append(record)
                    continue
                await set_item_decision(
                    session,
                    item_id=item_id,
                    expected_fingerprint=selection.fingerprint,
                    expected_item_lock_version=item_versions[item_id],
                    decision="suitable",
                    comment=None,
                    reviewer_user_id=args.reviewer,
                    decision_source="historical_manifest",
                    source_ref=target["source_ref"],
                )
                missing_decisions.append(target)
            await session.commit()
            report.update(
                {
                    "decisions_added": len(missing_decisions),
                    "decisions_preserved": preserved_decisions,
                    "conflicts": conflicts,
                    "publication": "not_changed; use the explicit owner publication endpoint",
                }
            )
            print(json.dumps(report, sort_keys=True))
            return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
