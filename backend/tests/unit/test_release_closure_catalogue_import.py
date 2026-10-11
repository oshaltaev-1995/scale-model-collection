"""RELEASE-CLOSURE-3 bounded canonical Catalogue import contracts."""

from __future__ import annotations

import hashlib
import json
import runpy
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "release_closure_catalogue_import.py"


def _load() -> dict[str, Any]:
    return runpy.run_path(str(SCRIPT), run_name="release_closure_catalogue_import_test")


def _copy(table: str, columns: list[str], rows: list[list[str]]) -> str:
    body = "\n".join("\t".join(row) for row in rows)
    return (
        f"COPY public.{table} ({', '.join(columns)}) FROM stdin;\n{body}{'\n' if body else ''}\\.\n"
    )


def test_export_projects_only_allowlisted_catalogue_data_and_scrubs_operator_ids(
    tmp_path: Path,
) -> None:
    functions = _load()
    dump = tmp_path / "database.dump"
    dump.write_bytes(b"verified archive")
    dump_sha256 = hashlib.sha256(dump.read_bytes()).hexdigest()
    source_manifest = tmp_path / "manifest.json"
    source_manifest.write_text(
        json.dumps(
            {
                "backup_id": "canonical-backup",
                "application_commit": "a" * 40,
                "alembic_revision": "20261004_0041",
                "database": {
                    "path": "database.dump",
                    "byte_size": dump.stat().st_size,
                    "sha256": dump_sha256,
                    "counts": {
                        "catalogue_items": 1,
                        "catalogue_media": 1,
                        "catalogue_media_derivatives": 1,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    table_data: dict[str, str] = {
        "alembic_version": _copy("alembic_version", ["version_num"], [["20261004_0041"]]),
        "catalogue_items": _copy("catalogue_items", ["id"], [["item-id"]]),
        "catalogue_illustration_item_plans": _copy(
            "catalogue_illustration_item_plans",
            ["id", "planning_status"],
            [["plan-id", "covered"]],
        ),
        "catalogue_illustration_jobs": _copy(
            "catalogue_illustration_jobs",
            ["id", "reviewer_user_id"],
            [["job-id", "historical-reviewer"]],
        ),
        "catalogue_media": _copy(
            "catalogue_media",
            [
                "id",
                "submitter_user_id",
                "reviewer_user_id",
                "original_storage_key",
                "objects_deleted_at",
                "content_kind",
                "processing_status",
            ],
            [
                [
                    "media-id",
                    "historical-submitter",
                    "historical-reviewer",
                    "catalogue-media/originals/media.webp",
                    r"\N",
                    "prototype_illustration",
                    "approved",
                ]
            ],
        ),
        "catalogue_media_derivatives": _copy(
            "catalogue_media_derivatives",
            ["id", "catalogue_media_id", "storage_key"],
            [["derivative-id", "media-id", "catalogue-media/derivatives/thumb.webp"]],
        ),
    }
    for spec in functions["TABLES"]:
        table_data.setdefault(spec.name, _copy(spec.name, ["id"], []))

    globals_ = functions["export_bundle"].__globals__
    globals_["_run_pg_restore"] = lambda _binary, _dump, table: table_data[table]
    destination = tmp_path / "bundle"
    result = functions["export_bundle"](
        dump=dump,
        source_manifest=source_manifest,
        destination=destination,
        pg_restore=Path("/fixed/pg_restore"),
    )

    assert result["source"]["backup_id"] == "canonical-backup"
    assert result["catalogue"] == {
        "active_approved_prototype_illustrations": 1,
        "covered_illustration_plans": 1,
        "item_count": 1,
        "required_object_key_count": 2,
        "required_object_keys_sha256": hashlib.sha256(
            b"catalogue-media/derivatives/thumb.webp\ncatalogue-media/originals/media.webp\n"
        ).hexdigest(),
    }
    media = (destination / "catalogue_media.copy").read_text(encoding="utf-8")
    assert "historical-submitter" not in media
    assert "historical-reviewer" not in media
    assert "media-id\t\\N\t\\N\t" in media
    jobs = (destination / "catalogue_illustration_jobs.copy").read_text(encoding="utf-8")
    assert "historical-reviewer" not in jobs
    assert result["privacy_projection"]["excluded_domains"] == [
        "accounts",
        "authentication",
        "collections",
        "user_catalogue_workflows",
        "audit",
        "background_jobs",
    ]
    functions["load_bundle"](destination)


def test_storage_verification_requires_every_active_catalogue_object(tmp_path: Path) -> None:
    functions = _load()
    bundle = tmp_path / "bundle"
    bundle.mkdir(mode=0o700)
    entries = []
    for spec in functions["TABLES"]:
        path = bundle / f"{spec.name}.copy"
        path.write_text("id\n", encoding="utf-8")
        path.chmod(0o600)
        entries.append(
            {
                "columns": ["id"],
                "file": path.name,
                "row_count": 0,
                "scrubbed": {},
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "table": spec.name,
            }
        )
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "format_version": 1,
                "source": {"alembic_revision": "20261004_0041"},
                "required_object_keys": ["catalogue-media/originals/a.webp"],
                "tables": entries,
            }
        ),
        encoding="utf-8",
    )
    (bundle / "manifest.json").chmod(0o600)
    inventory = tmp_path / "inventory.json"
    inventory.write_text(
        json.dumps({"objects": [{"key": "catalogue-media/originals/a.webp"}]}),
        encoding="utf-8",
    )

    result = functions["verify_storage_manifest"](bundle, inventory)
    assert result["status"] == "verified"
    assert result["missing_object_key_count"] == 0

    inventory.write_text(json.dumps({"objects": []}), encoding="utf-8")
    with pytest.raises(functions["CatalogueImportError"], match="misses required key ids"):
        functions["verify_storage_manifest"](bundle, inventory)


def test_bundle_rejects_tampering_and_broad_permissions(tmp_path: Path) -> None:
    functions = _load()
    bundle = tmp_path / "bundle"
    bundle.mkdir(mode=0o700)
    entries = []
    for spec in functions["TABLES"]:
        path = bundle / f"{spec.name}.copy"
        path.write_text("id\n", encoding="utf-8")
        path.chmod(0o600)
        entries.append(
            {
                "columns": ["id"],
                "file": path.name,
                "row_count": 0,
                "scrubbed": {},
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "table": spec.name,
            }
        )
    manifest = bundle / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "format_version": 1,
                "source": {"alembic_revision": "20261004_0041"},
                "tables": entries,
            }
        ),
        encoding="utf-8",
    )
    manifest.chmod(0o600)

    (bundle / f"{functions['TABLES'][0].name}.copy").write_text("id\ntampered\n")
    with pytest.raises(functions["CatalogueImportError"], match="checksum mismatch"):
        functions["load_bundle"](bundle)

    bundle.chmod(0o755)
    with pytest.raises(functions["CatalogueImportError"], match="owner-only"):
        functions["load_bundle"](bundle)


def test_bundle_rejects_broad_manifest_permissions(tmp_path: Path) -> None:
    functions = _load()
    bundle = tmp_path / "bundle"
    bundle.mkdir(mode=0o700)
    entries = []
    for spec in functions["TABLES"]:
        path = bundle / f"{spec.name}.copy"
        path.write_text("id\n", encoding="utf-8")
        path.chmod(0o600)
        entries.append(
            {
                "columns": ["id"],
                "file": path.name,
                "row_count": 0,
                "scrubbed": {},
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "table": spec.name,
            }
        )
    manifest = bundle / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "format_version": 1,
                "source": {"alembic_revision": "20261004_0041"},
                "tables": entries,
            }
        ),
        encoding="utf-8",
    )
    manifest.chmod(0o644)

    with pytest.raises(functions["CatalogueImportError"], match="manifest permissions"):
        functions["load_bundle"](bundle)
