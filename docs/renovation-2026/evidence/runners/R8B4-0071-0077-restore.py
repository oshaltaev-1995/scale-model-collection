#!/usr/bin/env python3
"""Prove the populated isolated 0071 -> restore -> 0077 path for R8B4."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

APP_ROOT = Path(
    os.environ.get("R8B4_APP_ROOT", "/Users/olegshaltaev/Code/scale-model-collection")
).resolve()
EVIDENCE_ROOT = Path(
    os.environ.get(
        "R8B4_EVIDENCE_ROOT",
        "/Users/olegshaltaev/Code/scale-model-collection-r8a/"
        "artifacts/renovation-2026/R8B4-20261109-01",
    )
).resolve()
SOURCE_REVISION = "20261031_0071"
TARGET_REVISION = "20261108_0077"
EXPECTED_APPLICATION_SHA = os.environ.get(
    "R8B4_EXPECTED_APPLICATION_SHA", "081f41ea33e1694366652384b61279c0e219fff6"
)

if not (APP_ROOT / "scripts/infra2b_local_restore_drill.py").is_file():
    raise RuntimeError("R8B4 application root does not contain the restore drill")

sys.path.insert(0, str(APP_ROOT))

from scripts.infra2b_local_restore_drill import (  # noqa: E402
    COMPOSE_FILE,
    _environment,
    _json,
    _revision_rows,
    _run,
    _start_isolated_services,
    _validate_compose_before_daemon,
)


def _query(compose: tuple[str, ...], environment: dict[str, str], service: str, sql: str) -> str:
    database = "smc_p713_source_test" if service == "source-db" else "smc_p713_restore_test"
    return _run(
        *compose,
        "exec",
        "-T",
        service,
        "psql",
        "-U",
        "smc_migration",
        "-d",
        database,
        "-Atc",
        sql,
        environment=environment,
    ).strip()


def _counts(compose: tuple[str, ...], environment: dict[str, str], service: str) -> dict[str, int]:
    tables = (
        "users",
        "collections",
        "collection_items",
        "media",
        "media_derivatives",
        "catalogue_manufacturers",
        "catalogue_items",
        "catalogue_media",
        "catalogue_media_derivatives",
    )
    query = " UNION ALL ".join(
        f"SELECT '{table}', count(*)::bigint FROM {table}"  # noqa: S608 - fixed local allowlist
        for table in tables
    )
    rows = _query(compose, environment, service, query)
    return {name: int(value) for name, value in (line.split("|", 1) for line in rows.splitlines())}


def _storage_probe(compose: tuple[str, ...], environment: dict[str, str]) -> dict[str, Any]:
    program = r"""
import hashlib, json
from pathlib import Path
import boto3
from botocore.client import Config

def secret(name):
    return Path('/run/secrets/' + name).read_text(encoding='utf-8').strip()

def client(endpoint, access, secret_key):
    return boto3.client(
        's3', endpoint_url=endpoint, region_name='garage',
        aws_access_key_id=access, aws_secret_access_key=secret_key,
        config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}),
    )

source = client('http://source-storage:3900', secret('source_access_key'), secret('source_secret_key'))
restore = client('http://restore-storage:3900', secret('restore_access_key'), secret('restore_secret_key'))

def inventory(api, bucket):
    result = {}
    paginator = api.get_paginator('list_objects_v2')
    for page in paginator.paginate(Bucket=bucket):
        for row in page.get('Contents', []):
            key = row['Key']
            body = api.get_object(Bucket=bucket, Key=key)['Body'].read()
            result[key] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    return dict(sorted(result.items()))

source_before = inventory(source, 'p713-source')
restore_before = inventory(restore, 'p713-restore')
if source_before != restore_before or len(source_before) != 8:
    raise SystemExit('restored inventory differs before probes')

extra_key = 'r8b4/probe-extra'
restore.put_object(Bucket='p713-restore', Key=extra_key, Body=b'extra')
with_extra = inventory(restore, 'p713-restore')
extra_detected = sorted(set(with_extra) - set(source_before))
restore.delete_object(Bucket='p713-restore', Key=extra_key)

missing_key = sorted(source_before)[0]
restore.delete_object(Bucket='p713-restore', Key=missing_key)
with_missing = inventory(restore, 'p713-restore')
missing_detected = sorted(set(source_before) - set(with_missing))
body = source.get_object(Bucket='p713-source', Key=missing_key)['Body'].read()
restore.put_object(Bucket='p713-restore', Key=missing_key, Body=body)
restore_after = inventory(restore, 'p713-restore')
if restore_after != source_before:
    raise SystemExit('probe cleanup did not restore exact inventory')

print(json.dumps({
    'count': len(source_before),
    'exact_match_before': True,
    'exact_match_after_probe_cleanup': True,
    'extra_detected': extra_detected,
    'missing_detected': missing_detected,
    'objects': source_before,
}, sort_keys=True))
"""
    return _json(
        _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "--entrypoint",
            "python3",
            "backup-tool",
            "-c",
            program,
            environment=environment,
        )
    )


def main() -> None:
    started = time.monotonic()
    application_sha = _run("git", "rev-parse", "HEAD", environment=os.environ.copy()).strip()
    if application_sha != EXPECTED_APPLICATION_SHA:
        raise RuntimeError(
            "R8B4 restore runner application mismatch: "
            f"expected {EXPECTED_APPLICATION_SHA}, found {application_sha}"
        )

    EVIDENCE_ROOT.joinpath("results").mkdir(parents=True, exist_ok=True)
    project = "smc-r8b4-0071-" + secrets.token_hex(4)
    compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
    result: dict[str, Any] = {
        "application_sha": application_sha,
        "project": project,
        "source_revision": SOURCE_REVISION,
        "target_revision": TARGET_REVISION,
    }
    with tempfile.TemporaryDirectory(prefix="smc-r8b4-0071-") as temporary:
        secret_root = Path(temporary)
        secret_root.chmod(0o700)
        environment = _environment(secret_root / "secrets", expected_revision=SOURCE_REVISION)
        try:
            result["compose_contract"] = _validate_compose_before_daemon(compose, environment)
            _start_isolated_services(compose, environment)
            empty_target = _query(
                compose,
                environment,
                "restore-db",
                "SELECT to_regclass('public.alembic_version') IS NULL",
            )
            if empty_target != "t":
                raise RuntimeError("restore target was not empty")
            result["empty_target_before_restore"] = True

            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--entrypoint",
                "uv",
                "migrate-source",
                "run",
                "--no-sync",
                "alembic",
                "upgrade",
                SOURCE_REVISION,
                environment=environment,
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "fixture",
                environment=environment,
            )
            source_rows = _revision_rows(compose, environment, service="source-db")
            if source_rows != (SOURCE_REVISION,):
                raise RuntimeError(f"unexpected source revision: {source_rows}")
            source_counts = _counts(compose, environment, "source-db")
            if any(value < 1 for value in source_counts.values()):
                raise RuntimeError("populated 0071 control dataset is incomplete")
            result["source_counts"] = source_counts

            backup = _json(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "backup",
                    environment=environment,
                )
            )
            if backup.get("alembic_revision") != SOURCE_REVISION:
                raise RuntimeError("backup metadata did not retain 0071")
            restored = _json(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "restore",
                    environment=environment,
                )
            )
            restored_rows = _revision_rows(compose, environment, service="restore-db")
            if restored_rows != (SOURCE_REVISION,):
                raise RuntimeError("restore did not land at 0071 before migration")
            restored_counts = _counts(compose, environment, "restore-db")
            if restored_counts != source_counts:
                raise RuntimeError("restored 0071 database control counts differ")

            _run(
                *compose,
                "--profile",
                "restore",
                "run",
                "--rm",
                "migrate-restore",
                environment=environment,
            )
            final_rows = _revision_rows(compose, environment, service="restore-db")
            if final_rows != (TARGET_REVISION,):
                raise RuntimeError(f"unexpected final revision: {final_rows}")
            final_counts = _counts(compose, environment, "restore-db")
            if final_counts != source_counts:
                raise RuntimeError("0071 -> 0077 migration changed control row counts")

            publication = _query(
                compose,
                environment,
                "restore-db",
                "SELECT json_build_object("
                "'candidate_state',(SELECT processing_status FROM catalogue_media "
                "WHERE id='71300000-0000-4000-8000-000000000007'),"
                "'item_publication_events',(SELECT count(*) FROM catalogue_media_item_publications),"
                "'r7_jobs',(SELECT count(*) FROM r7_media_recovery_jobs),"
                "'r7_seal_trigger',EXISTS(SELECT 1 FROM pg_trigger WHERE "
                "tgrelid='r7_generation_packets'::regclass AND "
                "tgname='trg_r7_generation_packets_seal_only' AND tgenabled='O' "
                "AND NOT tgisinternal))",
            )
            result["publication_and_r7"] = json.loads(publication)

            _run(
                *compose,
                "--profile",
                "restore",
                "up",
                "--no-build",
                "-d",
                "--wait",
                "restore-backend",
                "restore-worker",
                environment=environment,
            )
            smoke_output = _run(
                *compose,
                "--profile",
                "restore",
                "run",
                "--rm",
                "restore-smoke",
                environment=environment,
            )
            if "PASS restored authenticated collection/private/Catalogue media" not in smoke_output:
                raise RuntimeError("restored application/private-media smoke did not pass")

            result.update(
                {
                    "backup": backup,
                    "restore": restored,
                    "restored_0071_counts": restored_counts,
                    "final_0077_counts": final_counts,
                    "final_revision_rows": list(final_rows),
                    "private_and_catalogue_smoke": "passed",
                    "storage": _storage_probe(compose, environment),
                    "duration_seconds": round(time.monotonic() - started, 3),
                    "status": "verified",
                }
            )
            target = EVIDENCE_ROOT / "results/restore-0071-0077.json"
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
            print(json.dumps(result, sort_keys=True), flush=True)
        finally:
            _run(
                *compose,
                "--profile",
                "verify",
                "--profile",
                "restore",
                "down",
                "--volumes",
                "--remove-orphans",
                environment=environment,
                capture=False,
            )
            shutil.rmtree(secret_root, ignore_errors=True)


if __name__ == "__main__":
    main()
