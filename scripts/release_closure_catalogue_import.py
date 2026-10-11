#!/usr/bin/env python3
"""Build and import a privacy-bounded canonical Catalogue bundle.

The exporter reads a verified PostgreSQL custom archive without restoring it.  The importer
accepts only the fixed Catalogue table allowlist below, requires empty target Catalogue tables,
and commits all rows in one transaction.  Historical operator identities are deliberately
removed; stable Catalogue, provenance, illustration, and media identities are preserved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

FORMAT_VERSION = 1
MAX_SECRET_BYTES = 16 * 1024
EXPECTED_SOURCE_REVISION = "20261004_0041"
EXPECTED_TARGET_REVISION = "20261010_0051"


class TableSpec(NamedTuple):
    name: str
    scrub_columns: tuple[str, ...] = ()


# Dependency order is significant.  User-owned catalogue workflow tables (contributions,
# merges, dismissals), audit events, background jobs, and every Collection/account table are
# intentionally excluded.
TABLES = (
    TableSpec("catalogue_manufacturers"),
    TableSpec("catalogue_brands"),
    TableSpec("catalogue_scales"),
    TableSpec("catalogue_series"),
    TableSpec("catalogue_sources"),
    TableSpec("catalogue_ingestion_batches"),
    TableSpec("catalogue_items"),
    TableSpec("catalogue_source_records"),
    TableSpec("catalogue_aliases"),
    TableSpec("catalogue_item_source_links"),
    TableSpec("catalogue_variants"),
    TableSpec("catalogue_article_codes"),
    TableSpec("catalogue_article_assignments"),
    TableSpec("catalogue_price_evidence"),
    TableSpec("catalogue_production_assignments"),
    TableSpec("catalogue_fact_assertions"),
    TableSpec("catalogue_illustration_jobs", ("reviewer_user_id",)),
    TableSpec("catalogue_illustration_item_plans"),
    TableSpec("catalogue_media", ("submitter_user_id", "reviewer_user_id")),
    TableSpec("catalogue_media_derivatives"),
    TableSpec("catalogue_illustration_references"),
    TableSpec("catalogue_illustration_attempts"),
)

UNRELATED_TABLES = (
    "users",
    "public_profiles",
    "collections",
    "collection_items",
    "sessions",
    "export_jobs",
)


class CatalogueImportError(RuntimeError):
    """The bounded Catalogue projection or import could not be proven safe."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".partial")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(
                value, output, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogueImportError(f"invalid JSON document: {path.name}") from exc
    if not isinstance(value, dict):
        raise CatalogueImportError(f"JSON document is not an object: {path.name}")
    return dict(value)


def _run_pg_restore(pg_restore: Path, dump: Path, table: str) -> str:
    try:
        result = subprocess.run(
            [
                str(pg_restore),
                "--data-only",
                "--table",
                table,
                "--file=-",
                str(dump),
            ],
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CatalogueImportError(
            "pg_restore could not read the source archive"
        ) from exc
    if result.returncode:
        raise CatalogueImportError(f"pg_restore failed for allowlisted table {table}")
    return result.stdout


def _extract_copy(sql: str, table: str) -> tuple[list[str], list[str]]:
    lines = sql.splitlines()
    prefix = f"COPY public.{table} ("
    matches = [index for index, line in enumerate(lines) if line.startswith(prefix)]
    if len(matches) != 1:
        raise CatalogueImportError(f"source archive has ambiguous data for {table}")
    start = matches[0]
    header = lines[start]
    suffix = ") FROM stdin;"
    if not header.endswith(suffix):
        raise CatalogueImportError(f"source COPY header is invalid for {table}")
    columns = [value.strip() for value in header[len(prefix) : -len(suffix)].split(",")]
    try:
        end = lines.index(r"\.", start + 1)
    except ValueError as exc:
        raise CatalogueImportError(
            f"source COPY body is incomplete for {table}"
        ) from exc
    rows = lines[start + 1 : end]
    if any(len(row.split("\t")) != len(columns) for row in rows):
        raise CatalogueImportError(f"source COPY row shape is invalid for {table}")
    return columns, rows


def _scrub_rows(
    columns: list[str], rows: list[str], scrub_columns: tuple[str, ...]
) -> tuple[list[str], dict[str, int]]:
    indexes: dict[str, int] = {}
    for column in scrub_columns:
        try:
            indexes[column] = columns.index(column)
        except ValueError as exc:
            raise CatalogueImportError(
                f"required privacy column is missing: {column}"
            ) from exc
    scrubbed = {column: 0 for column in scrub_columns}
    output: list[str] = []
    for row in rows:
        fields = row.split("\t")
        for column, index in indexes.items():
            if fields[index] != r"\N":
                scrubbed[column] += 1
                fields[index] = r"\N"
        output.append("\t".join(fields))
    return output, scrubbed


def _copy_file(path: Path, columns: list[str], rows: list[str]) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
        output.write("\t".join(columns) + "\n")
        for row in rows:
            output.write(row + "\n")
        output.flush()
        os.fsync(output.fileno())


def _row_dicts(columns: list[str], rows: list[str]) -> list[dict[str, str]]:
    return [dict(zip(columns, row.split("\t"), strict=True)) for row in rows]


def export_bundle(
    *, dump: Path, source_manifest: Path, destination: Path, pg_restore: Path
) -> dict[str, Any]:
    if destination.exists():
        raise CatalogueImportError("bundle destination already exists")
    source = _load_json(source_manifest)
    database = source.get("database")
    if not isinstance(database, dict):
        raise CatalogueImportError("source backup manifest has no database contract")
    if source.get("alembic_revision") != EXPECTED_SOURCE_REVISION:
        raise CatalogueImportError(
            "source checkpoint schema is not the approved canonical revision"
        )
    if int(database.get("byte_size", -1)) != dump.stat().st_size:
        raise CatalogueImportError(
            "source database size does not match its backup manifest"
        )
    source_sha256 = _sha256(dump)
    if database.get("sha256") != source_sha256:
        raise CatalogueImportError(
            "source database checksum does not match its backup manifest"
        )

    destination.mkdir(mode=0o700, parents=True)
    table_manifest: list[dict[str, Any]] = []
    extracted: dict[str, tuple[list[str], list[str]]] = {}
    try:
        revision_columns, revision_rows = _extract_copy(
            _run_pg_restore(pg_restore, dump, "alembic_version"), "alembic_version"
        )
        if revision_columns != ["version_num"] or revision_rows != [
            EXPECTED_SOURCE_REVISION
        ]:
            raise CatalogueImportError(
                "source archive revision does not match the manifest"
            )

        for spec in TABLES:
            columns, rows = _extract_copy(
                _run_pg_restore(pg_restore, dump, spec.name), spec.name
            )
            rows, scrubbed = _scrub_rows(columns, rows, spec.scrub_columns)
            extracted[spec.name] = (columns, rows)
            path = destination / f"{spec.name}.copy"
            _copy_file(path, columns, rows)
            table_manifest.append(
                {
                    "columns": columns,
                    "file": path.name,
                    "row_count": len(rows),
                    "scrubbed": scrubbed,
                    "sha256": _sha256(path),
                    "table": spec.name,
                }
            )

        counts = {entry["table"]: entry["row_count"] for entry in table_manifest}
        expected_counts = database.get("counts")
        if not isinstance(expected_counts, dict):
            raise CatalogueImportError("source backup manifest has no logical counts")
        for table in (
            "catalogue_items",
            "catalogue_media",
            "catalogue_media_derivatives",
        ):
            if counts[table] != int(expected_counts.get(table, -1)):
                raise CatalogueImportError(
                    f"source logical count does not reconcile for {table}"
                )

        media_columns, media_rows = extracted["catalogue_media"]
        media = _row_dicts(media_columns, media_rows)
        plans_columns, plans_rows = extracted["catalogue_illustration_item_plans"]
        plans = _row_dicts(plans_columns, plans_rows)
        active_media_ids = {
            row["id"] for row in media if row["objects_deleted_at"] == r"\N"
        }
        required_keys = {
            row["original_storage_key"]
            for row in media
            if row["id"] in active_media_ids and row["original_storage_key"] != r"\N"
        }
        derivative_columns, derivative_rows = extracted["catalogue_media_derivatives"]
        derivatives = _row_dicts(derivative_columns, derivative_rows)
        required_keys.update(
            row["storage_key"]
            for row in derivatives
            if row["catalogue_media_id"] in active_media_ids
        )
        approved = sum(
            row["content_kind"] == "prototype_illustration"
            and row["processing_status"] == "approved"
            and row["objects_deleted_at"] == r"\N"
            for row in media
        )
        covered = sum(row["planning_status"] == "covered" for row in plans)
        if covered != counts["catalogue_items"]:
            raise CatalogueImportError(
                "canonical Catalogue is not fully covered by illustration plans"
            )
        if not required_keys:
            raise CatalogueImportError(
                "canonical Catalogue has no active media object references"
            )

        bundle = {
            "format_version": FORMAT_VERSION,
            "created_at": datetime.now(UTC).isoformat(),
            "source": {
                "alembic_revision": source["alembic_revision"],
                "application_commit": source.get("application_commit"),
                "backup_id": source.get("backup_id"),
                "database_sha256": source_sha256,
            },
            "privacy_projection": {
                "excluded_domains": [
                    "accounts",
                    "authentication",
                    "collections",
                    "user_catalogue_workflows",
                    "audit",
                    "background_jobs",
                ],
                "historical_operator_identity_fields_scrubbed": True,
            },
            "catalogue": {
                "active_approved_prototype_illustrations": approved,
                "covered_illustration_plans": covered,
                "item_count": counts["catalogue_items"],
                "required_object_key_count": len(required_keys),
                "required_object_keys_sha256": hashlib.sha256(
                    ("\n".join(sorted(required_keys)) + "\n").encode()
                ).hexdigest(),
            },
            "required_object_keys": sorted(required_keys),
            "tables": table_manifest,
        }
        _atomic_json(destination / "manifest.json", bundle)
        return bundle
    except BaseException:
        for child in destination.iterdir():
            child.unlink()
        destination.rmdir()
        raise


def load_bundle(path: Path) -> dict[str, Any]:
    if path.stat().st_mode & 0o077:
        raise CatalogueImportError("bundle directory permissions must be owner-only")
    manifest_path = path / "manifest.json"
    if not manifest_path.is_file() or manifest_path.stat().st_mode & 0o077:
        raise CatalogueImportError("bundle manifest permissions are invalid")
    manifest = _load_json(manifest_path)
    if manifest.get("format_version") != FORMAT_VERSION:
        raise CatalogueImportError("bundle format is unsupported")
    source = manifest.get("source")
    if (
        not isinstance(source, dict)
        or source.get("alembic_revision") != EXPECTED_SOURCE_REVISION
    ):
        raise CatalogueImportError("bundle source revision is not approved")
    entries = manifest.get("tables")
    if not isinstance(entries, list) or [entry.get("table") for entry in entries] != [
        spec.name for spec in TABLES
    ]:
        raise CatalogueImportError("bundle table allowlist/order is invalid")
    for spec, raw_entry in zip(TABLES, entries, strict=True):
        if not isinstance(raw_entry, dict):
            raise CatalogueImportError("bundle table entry is invalid")
        entry = dict(raw_entry)
        if Path(str(entry.get("file"))).name != f"{spec.name}.copy":
            raise CatalogueImportError("bundle table path is invalid")
        table_path = path / f"{spec.name}.copy"
        if not table_path.is_file() or table_path.stat().st_mode & 0o077:
            raise CatalogueImportError("bundle table file permissions are invalid")
        if _sha256(table_path) != entry.get("sha256"):
            raise CatalogueImportError(f"bundle checksum mismatch for {spec.name}")
        with table_path.open(encoding="utf-8") as source_file:
            header = source_file.readline().rstrip("\n").split("\t")
            row_count = sum(1 for _ in source_file)
        if header != entry.get("columns") or row_count != entry.get("row_count"):
            raise CatalogueImportError(f"bundle shape mismatch for {spec.name}")
    return manifest


def verify_storage_manifest(
    bundle_path: Path, storage_manifest_path: Path
) -> dict[str, Any]:
    bundle = load_bundle(bundle_path)
    storage = _load_json(storage_manifest_path)
    objects = storage.get("objects")
    if not isinstance(objects, list):
        raise CatalogueImportError("storage inventory has no object list")
    inventory = {
        str(item.get("key"))
        for item in objects
        if isinstance(item, dict) and isinstance(item.get("key"), str)
    }
    required = set(bundle.get("required_object_keys", []))
    missing = sorted(required - inventory)
    if missing:
        identifiers = [hashlib.sha256(key.encode()).hexdigest()[:16] for key in missing]
        raise CatalogueImportError(
            f"storage inventory misses required key ids: {identifiers[:10]}"
        )
    return {
        "status": "verified",
        "required_object_key_count": len(required),
        "storage_object_count": len(inventory),
        "missing_object_key_count": 0,
    }


def _secret(path: Path) -> str:
    metadata = path.stat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
        raise CatalogueImportError("database password file permissions are invalid")
    value = path.read_bytes().rstrip(b"\r\n")
    if not value or len(value) > MAX_SECRET_BYTES or b"\n" in value or b"\r" in value:
        raise CatalogueImportError("database password file content is invalid")
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CatalogueImportError("database password is not UTF-8") from exc


def _one(cursor: Any) -> Any:
    row = cursor.fetchone()
    if row is None:
        raise CatalogueImportError("database verification returned no row")
    return row[0]


def _counts(connection: Any, tables: tuple[str, ...]) -> dict[str, int]:
    return {
        table: int(_one(connection.execute(f'SELECT count(*) FROM "{table}"')))
        for table in tables
    }


def import_bundle(
    *, bundle_path: Path, expected_backup_id: str, evidence_path: Path | None
) -> dict[str, Any]:
    bundle = load_bundle(bundle_path)
    source = bundle["source"]
    if source.get("backup_id") != expected_backup_id:
        raise CatalogueImportError(
            "bundle backup identity is not the approved checkpoint"
        )
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - operator image contract
        raise CatalogueImportError("psycopg is required for import") from exc

    password_file = Path(os.environ["SMC_DB_MIGRATION_PASSWORD_FILE"])
    connection = psycopg.connect(
        host=os.environ["SMC_DB_HOST"],
        port=int(os.environ.get("SMC_DB_PORT", "5432")),
        dbname=os.environ["SMC_DB_NAME"],
        user=os.environ["SMC_DB_USER"],
        password=_secret(password_file),
        connect_timeout=10,
    )
    try:
        with connection.transaction():
            connection.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            connection.execute("SET LOCAL lock_timeout = '10s'")
            connection.execute("SET LOCAL statement_timeout = '15min'")
            connection.execute("SELECT pg_advisory_xact_lock(741704042051)")
            revision = str(
                _one(connection.execute("SELECT version_num FROM alembic_version"))
            )
            if revision != EXPECTED_TARGET_REVISION:
                raise CatalogueImportError(
                    "target database is not at the approved schema revision"
                )

            target_before = _counts(connection, tuple(spec.name for spec in TABLES))
            occupied = {name: count for name, count in target_before.items() if count}
            if occupied:
                raise CatalogueImportError(
                    f"target Catalogue is not empty: {sorted(occupied)}"
                )
            unrelated_before = _counts(connection, UNRELATED_TABLES)

            for entry in bundle["tables"]:
                table = str(entry["table"])
                columns = [str(column) for column in entry["columns"]]
                target_columns = {
                    str(row[0])
                    for row in connection.execute(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = %s",
                        (table,),
                    ).fetchall()
                }
                missing_columns = sorted(set(columns) - target_columns)
                if missing_columns:
                    raise CatalogueImportError(
                        f"target schema is missing source columns for {table}: "
                        f"{missing_columns}"
                    )
                names = ",".join(f'"{column}"' for column in columns)
                copy_sql = f'COPY "{table}" ({names}) FROM STDIN'
                with (
                    connection.cursor().copy(copy_sql) as copy,
                    (bundle_path / str(entry["file"])).open(
                        encoding="utf-8"
                    ) as source_file,
                ):
                    source_file.readline()
                    for row in source_file:
                        copy.write(row)

            connection.execute("SET CONSTRAINTS ALL IMMEDIATE")
            target_after = _counts(connection, tuple(spec.name for spec in TABLES))
            expected = {
                str(entry["table"]): int(entry["row_count"])
                for entry in bundle["tables"]
            }
            if target_after != expected:
                raise CatalogueImportError(
                    "target Catalogue counts do not match the bundle"
                )
            unrelated_after = _counts(connection, UNRELATED_TABLES)
            if unrelated_after != unrelated_before:
                raise CatalogueImportError(
                    "unrelated production data changed during import"
                )

            approved = int(
                _one(
                    connection.execute(
                        "SELECT count(*) FROM catalogue_media "
                        "WHERE content_kind = 'prototype_illustration' "
                        "AND processing_status = 'approved' AND objects_deleted_at IS NULL"
                    )
                )
            )
            covered = int(
                _one(
                    connection.execute(
                        "SELECT count(*) FROM catalogue_illustration_item_plans "
                        "WHERE planning_status = 'covered'"
                    )
                )
            )
            catalogue = bundle["catalogue"]
            if approved != int(catalogue["active_approved_prototype_illustrations"]):
                raise CatalogueImportError(
                    "approved illustration count does not reconcile"
                )
            if covered != int(catalogue["covered_illustration_plans"]):
                raise CatalogueImportError(
                    "illustration coverage count does not reconcile"
                )
            linked_items = int(
                _one(
                    connection.execute(
                        "SELECT count(DISTINCT catalogue_item_id) FROM catalogue_item_source_links"
                    )
                )
            )
            if linked_items != int(catalogue["item_count"]):
                raise CatalogueImportError(
                    "canonical source identities do not cover every item"
                )
            duplicate_source_identities = int(
                _one(
                    connection.execute(
                        "SELECT count(*) FROM (SELECT source_id, source_record_key "
                        "FROM catalogue_item_source_links GROUP BY source_id, source_record_key "
                        "HAVING count(*) > 1) duplicate_identities"
                    )
                )
            )
            if duplicate_source_identities:
                raise CatalogueImportError(
                    "duplicate canonical source identities were imported"
                )

        result = {
            "status": "imported-verified",
            "source_backup_id": expected_backup_id,
            "source_database_sha256": source["database_sha256"],
            "source_alembic_revision": source["alembic_revision"],
            "target_alembic_revision": revision,
            "catalogue_items_before": target_before["catalogue_items"],
            "catalogue_items_after": target_after["catalogue_items"],
            "active_approved_prototype_illustrations": approved,
            "covered_illustration_plans": covered,
            "unrelated_counts_preserved": unrelated_after,
            "historical_operator_identities_imported": False,
            "imported_at": datetime.now(UTC).isoformat(),
        }
        if evidence_path is not None:
            _atomic_json(evidence_path, result)
        return result
    finally:
        connection.close()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser(
        "export", help="project a verified dump to a Catalogue bundle"
    )
    export.add_argument("--dump", type=Path, required=True)
    export.add_argument("--source-manifest", type=Path, required=True)
    export.add_argument("--destination", type=Path, required=True)
    export.add_argument("--pg-restore", type=Path, default=Path("/usr/bin/pg_restore"))
    verify = commands.add_parser(
        "verify-storage", help="prove active media keys exist in inventory"
    )
    verify.add_argument("--bundle", type=Path, required=True)
    verify.add_argument("--storage-manifest", type=Path, required=True)
    import_ = commands.add_parser(
        "import", help="atomically import a Catalogue-only bundle"
    )
    import_.add_argument("--bundle", type=Path, required=True)
    import_.add_argument("--expected-backup-id", required=True)
    import_.add_argument("--evidence", type=Path)
    return parser


def main() -> None:
    arguments = _parser().parse_args()
    try:
        if arguments.command == "export":
            result = export_bundle(
                dump=arguments.dump,
                source_manifest=arguments.source_manifest,
                destination=arguments.destination,
                pg_restore=arguments.pg_restore,
            )
            output = {
                "status": "exported-verified",
                "bundle": str(arguments.destination),
                "source": result["source"],
                "catalogue": result["catalogue"],
                "table_count": len(result["tables"]),
            }
        elif arguments.command == "verify-storage":
            output = verify_storage_manifest(
                arguments.bundle, arguments.storage_manifest
            )
        else:
            output = import_bundle(
                bundle_path=arguments.bundle,
                expected_backup_id=arguments.expected_backup_id,
                evidence_path=arguments.evidence,
            )
    except (CatalogueImportError, KeyError, OSError, ValueError) as exc:
        print(f"Catalogue import operation failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps(output, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
