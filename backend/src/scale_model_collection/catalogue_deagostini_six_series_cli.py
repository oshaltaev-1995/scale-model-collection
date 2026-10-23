"""CLI for the bounded six-series Catalogue reconciliation."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from scale_model_collection.catalogue_deagostini_six_series import (
    APPLY_CONFIRMATION,
    ROLLBACK_CONFIRMATION,
    activate_logos,
    load_manifest,
    reconcile,
    rollback,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.storage import S3ObjectStorage


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(prog="smc-deagostini-six-series")
    value.add_argument("--manifest", type=Path, required=True)
    value.add_argument("--operator-ref", required=True)
    value.add_argument("--apply", action="store_true")
    value.add_argument("--rollback", action="store_true")
    value.add_argument("--confirm")
    value.add_argument("--logo-directory", type=Path)
    return value


async def run(args: argparse.Namespace) -> int:
    if args.apply and args.rollback:
        raise SystemExit("choose either --apply or --rollback")
    if args.apply and args.confirm != APPLY_CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm {APPLY_CONFIRMATION}")
    if args.rollback and args.confirm != ROLLBACK_CONFIRMATION:
        raise SystemExit(f"--rollback requires --confirm {ROLLBACK_CONFIRMATION}")
    if args.logo_directory is not None and not args.apply:
        raise SystemExit("--logo-directory is valid only with --apply")
    manifest = load_manifest(args.manifest)
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    payload: dict[str, object]
    try:
        async with database.sessions() as session, session.begin():
            if args.rollback:
                await rollback(session, manifest, operator_ref=args.operator_ref)
                payload = {"status": "rolled_back", "manifest": manifest.schema_version}
            else:
                result = await reconcile(
                    session,
                    manifest,
                    apply=args.apply,
                    operator_ref=args.operator_ref,
                )
                payload = asdict(result)
        if args.logo_directory is not None:
            storage = S3ObjectStorage(settings)
            await storage.ensure_bucket(allowed_origin=str(settings.public_app_url))
            async with database.sessions() as session, session.begin():
                payload["logos_activated"] = await activate_logos(
                    session, storage, settings, manifest, args.logo_directory
                )
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(run(parser().parse_args())))


if __name__ == "__main__":
    main()
