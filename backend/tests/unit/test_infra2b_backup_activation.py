"""INFRA-2B independent backup activation safety contracts."""

from __future__ import annotations

import io
import json
import os
import runpy
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[3]
INSTALLER = ROOT / "scripts" / "infra2b_install_backup_credentials.py"
DESTINATION = ROOT / "scripts" / "infra2b_backup_destination.py"
BACKUP_TOOL = ROOT / "infra" / "backup" / "backup_tool.py"
PRODUCTION_ENVIRONMENT = ROOT / ".env.production.example"


def _load(path: Path, name: str) -> dict[str, Any]:
    return runpy.run_path(str(path), run_name=name)


def _client_error(status: int, operation: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": "AccessDenied"}, "ResponseMetadata": {"HTTPStatusCode": status}},
        operation,
    )


class _SmokeClient:
    def __init__(self, *, anonymous: bool = False) -> None:
        self.anonymous = anonymous
        self.objects: dict[str, bytes] = {}
        self.put_parameters: dict[str, object] = {}

    def head_bucket(self, **_: object) -> dict[str, object]:
        return {}

    def list_objects_v2(self, **_: object) -> dict[str, object]:
        if self.anonymous:
            raise _client_error(403, "ListObjectsV2")
        prefix = str(_.get("Prefix", ""))
        keys = [key for key in self.objects if key.startswith(prefix)]
        return {"KeyCount": len(keys), "Contents": [{"Key": key} for key in keys]}

    def get_paginator(self, _: str) -> _SmokeClient:
        return self

    def paginate(self, **parameters: object) -> list[dict[str, object]]:
        return [self.list_objects_v2(**parameters)]

    def delete_objects(self, *, Delete: dict[str, object], **_: object) -> dict[str, object]:  # noqa: N803
        for item in Delete["Objects"]:  # type: ignore[union-attr]
            self.objects.pop(str(item["Key"]), None)
        return {}

    def put_object(self, *, Key: str, Body: bytes, **parameters: object) -> dict[str, object]:  # noqa: N803
        self.put_parameters = parameters
        self.objects[Key] = Body
        return {}

    def get_object(self, *, Key: str, **_: object) -> dict[str, object]:  # noqa: N803
        if self.anonymous:
            raise _client_error(403, "GetObject")
        if Key not in self.objects:
            raise _client_error(404, "GetObject")
        return {"Body": io.BytesIO(self.objects[Key])}

    def delete_object(self, *, Key: str, **_: object) -> dict[str, object]:  # noqa: N803
        self.objects.pop(Key, None)
        return {}

    def head_object(self, *, Key: str, **_: object) -> dict[str, object]:  # noqa: N803
        if Key not in self.objects:
            raise _client_error(404, "HeadObject")
        return {}


class _InventoryPaginator:
    def __init__(self, pages: list[dict[str, object]]) -> None:
        self.pages = pages

    def paginate(self, **_: object) -> list[dict[str, object]]:
        return self.pages


class _InventoryClient:
    def __init__(self, pages: list[dict[str, object]]) -> None:
        self.paginator = _InventoryPaginator(pages)

    def get_paginator(self, operation: str) -> _InventoryPaginator:
        assert operation == "list_objects_v2"
        return self.paginator


def test_installer_writes_only_owner_protected_secrets_and_nonsecret_config(
    tmp_path: Path,
) -> None:
    functions = _load(INSTALLER, "infra2b_installer_test")
    secret_root = tmp_path / "secrets"
    config_root = tmp_path / "config"
    secret_root.mkdir(mode=0o700)
    config_root.mkdir(mode=0o750)
    config_path = config_root / "backup.env"
    uid = os.geteuid()
    gid = os.getegid()

    functions["_install_activation"](
        secret_root=secret_root,
        config_path=config_path,
        access_key=b"tenant:key-id",
        secret_key=b"provider-secret",
        repository_password=b"r" * 40,
        bucket="private-backup-bucket",
        root_uid=uid,
        root_gid=gid,
        operator_gid=gid,
    )

    for name in functions["SECRET_FILES"].values():
        assert (secret_root / name).stat().st_mode & 0o777 == 0o600
    assert config_path.stat().st_mode & 0o777 == 0o640
    rendered = config_path.read_text(encoding="utf-8")
    assert "s3:https://s3.cloud.ru/private-backup-bucket/restic" in rendered
    assert "SMC_BACKUP_S3_REGION=ru-central-1" in rendered
    assert "tenant:key-id" not in rendered
    assert "provider-secret" not in rendered
    assert (
        "SMC_HOST_BACKUP_SOURCE_S3_ACCESS_KEY_FILE=/etc/omaverstas/secrets/s3_access_key"
        in rendered
    )

    with pytest.raises(FileExistsError, match="rotation"):
        functions["_install_activation"](
            secret_root=secret_root,
            config_path=config_path,
            access_key=b"different:key",
            secret_key=b"different-secret",
            repository_password=b"x" * 40,
            bucket="private-backup-bucket",
            root_uid=uid,
            root_gid=gid,
            operator_gid=gid,
        )


def test_installer_accepts_provider_key_id_without_inventing_character_rules() -> None:
    functions = _load(INSTALLER, "infra2b_installer_identifier_test")

    assert functions["_assemble_access_key"]("tenant-id", "key/id+value=") == (
        b"tenant-id:key/id+value="
    )
    assert functions["_assemble_access_key"]("tenant-id", "tenant-id:key/id+value=") == (
        b"tenant-id:key/id+value="
    )
    with pytest.raises(ValueError, match="does not match"):
        functions["_assemble_access_key"]("tenant-id", "another-tenant:key-id")


def test_cloud_destination_smoke_is_private_integral_and_cleans_up() -> None:
    functions = _load(DESTINATION, "infra2b_destination_test")
    authenticated = _SmokeClient()
    anonymous = _SmokeClient(anonymous=True)

    result = functions["smoke"](authenticated, anonymous, "private-backup-bucket")

    assert result["status"] == "verified"
    assert result["bucket_private"] is True
    assert result["list_write_read_delete"] is True
    assert result["temporary_object_deleted"] is True
    assert "IfNoneMatch" not in authenticated.put_parameters
    assert authenticated.objects == {}


def test_anonymous_denial_accepts_definitive_4xx_but_not_service_failure() -> None:
    functions = _load(DESTINATION, "infra2b_destination_denial_test")

    def denied_with(status: int) -> None:
        raise _client_error(status, "GetObject")

    assert functions["_denied"](lambda: denied_with(400)) is True
    assert functions["_denied"](lambda: denied_with(403)) is True
    with pytest.raises(functions["ActivationError"], match="service error"):
        functions["_denied"](lambda: denied_with(500))


def test_cleanup_smoke_objects_is_strictly_namespaced() -> None:
    functions = _load(DESTINATION, "infra2b_destination_cleanup_test")
    client = _SmokeClient()
    client.objects = {
        "infra2b-smoke/failed-run": b"temporary",
        "restic/config": b"preserve",
    }

    result = functions["cleanup_smoke_objects"](
        {"SMC_BACKUP_BUCKET": "private-backup-bucket"}, client
    )

    assert result == {
        "status": "verified",
        "deleted_object_count": 1,
        "temporary_prefix_empty": True,
    }
    assert client.objects == {"restic/config": b"preserve"}


def test_snapshot_identity_is_reported_and_ambiguous_identity_fails() -> None:
    functions = _load(BACKUP_TOOL, "backup_tool_test")
    environment: dict[str, str] = {}
    globals_ = functions["_snapshot_for_backup_id"].__globals__
    globals_["_restic_snapshots"] = lambda _: [
        {"id": "a" * 64, "tags": ["p7.13", "backup-id=test"]}
    ]
    assert functions["_snapshot_for_backup_id"](environment, "test")["id"] == "a" * 64

    globals_["_restic_snapshots"] = lambda _: [
        {"id": "a" * 64, "tags": ["backup-id=test"]},
        {"id": "b" * 64, "tags": ["backup-id=test"]},
    ]
    with pytest.raises(functions["BackupError"], match="ambiguous"):
        functions["_snapshot_for_backup_id"](environment, "test")


def test_full_bucket_scope_lists_every_key_and_reconciles_database_subset() -> None:
    functions = _load(BACKUP_TOOL, "backup_tool_full_bucket_test")
    client = _InventoryClient(
        [
            {"Contents": [{"Key": "originals/b"}]},
            {
                "Contents": [
                    {"Key": "catalogue-illustration/candidates/c"},
                    {"Key": "originals/a"},
                ]
            },
        ]
    )

    assert functions["_list_bucket_keys"](client, "media") == [
        "catalogue-illustration/candidates/c",
        "originals/a",
        "originals/b",
    ]
    manifest = {
        "object_scope": "full_bucket",
        "database_reference_count": 2,
        "objects": [
            {"logical_class": "bucket_object", "object_key": "originals/a"},
            {"logical_class": "bucket_object", "object_key": "originals/b"},
            {
                "logical_class": "bucket_object",
                "object_key": "catalogue-illustration/candidates/c",
            },
        ],
    }
    functions["_reconcile_database_references"](
        manifest,
        {("private_original", "originals/a"), ("private_original", "originals/b")},
    )

    manifest["objects"] = manifest["objects"][1:]
    with pytest.raises(functions["BackupError"], match="missing from full bucket"):
        functions["_reconcile_database_references"](
            manifest,
            {("private_original", "originals/a"), ("private_original", "originals/b")},
        )


def test_database_reference_scope_remains_exact() -> None:
    functions = _load(BACKUP_TOOL, "backup_tool_reference_scope_test")
    manifest = {
        "object_scope": "database_references",
        "objects": [{"logical_class": "catalogue_original", "object_key": "catalogue/a"}],
    }
    references = {("catalogue_original", "catalogue/a")}

    functions["_reconcile_database_references"](manifest, references)
    with pytest.raises(functions["BackupError"], match="do not reconcile"):
        functions["_reconcile_database_references"](manifest, set())


def test_import_snapshot_is_idempotent_copy_plus_full_repository_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    functions = _load(BACKUP_TOOL, "backup_tool_import_test")
    source_repository = tmp_path / "repository"
    source_repository.mkdir()
    (source_repository / "config").write_text("encrypted repository", encoding="utf-8")
    source_password = tmp_path / "password"
    source_password.write_text("source-password", encoding="utf-8")
    source_password.chmod(0o600)
    snapshot = {
        "id": "1" * 64,
        "tree": "2" * 64,
        "time": "2026-10-04T18:10:38Z",
        "hostname": "omaverstas-production",
        "paths": ["/work/backup"],
    }
    commands: list[list[str]] = []
    globals_ = functions["import_snapshot"].__globals__

    def fake_run(command: list[str], *, env: dict[str, str] | None = None) -> str:
        commands.append(command)
        if command[1] == "snapshots":
            return json.dumps([snapshot])
        return ""

    globals_["_run"] = fake_run
    globals_["_restic_env"] = lambda: {"RESTIC_REPOSITORY": "destination"}
    globals_["_restic_init"] = lambda _: None
    globals_["_restic_snapshots"] = lambda _: [{**snapshot, "id": "3" * 64}]
    work_root = tmp_path / "work"
    monkeypatch.setenv("SMC_BACKUP_WORK_ROOT", str(work_root))

    result = functions["import_snapshot"](source_repository, source_password, snapshot["id"])

    assert result["status"] == "imported-verified"
    assert result["source_snapshot_id"] == "1" * 64
    assert result["snapshot_id"] == "3" * 64
    copy_command = next(command for command in commands if command[1] == "copy")
    staged_repository = Path(copy_command[copy_command.index("--from-repo") + 1])
    assert staged_repository != source_repository
    assert not staged_repository.exists()
    assert ["restic", "check", "--read-data"] in commands


def test_retention_check_is_nondestructive_dry_run() -> None:
    functions = _load(BACKUP_TOOL, "backup_tool_retention_test")
    calls: list[list[str]] = []
    globals_ = functions["retention_check"].__globals__
    globals_["_restic_env"] = lambda: {}
    globals_["_run"] = lambda command, **_: calls.append(command) or ""

    result = functions["retention_check"]()

    assert result == {"status": "verified", "destructive_changes": False}
    assert "--dry-run" in calls[0]
    assert "--prune" not in calls[0]


def test_production_template_selects_independent_cloud_ru_backup_and_keeps_feature_off() -> None:
    values = {
        name: value
        for line in PRODUCTION_ENVIRONMENT.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
        for name, value in [line.split("=", 1)]
    }
    assert values["SMC_BACKUP_REPOSITORY"] == (
        "s3:https://s3.cloud.ru/<private-cloud-ru-backup-bucket>/restic"
    )
    assert values["SMC_BACKUP_S3_REGION"] == "ru-central-1"
    assert values["SMC_HOST_BACKUP_SOURCE_S3_ACCESS_KEY_FILE"].endswith("/s3_access_key")
    assert values["SMC_HOST_BACKUP_SOURCE_S3_SECRET_KEY_FILE"].endswith("/s3_secret_key")
    assert values["SMC_MESSAGING_EXCHANGE_ENABLED"] == "false"
    assert "Tenant ID" not in json.dumps(values)
