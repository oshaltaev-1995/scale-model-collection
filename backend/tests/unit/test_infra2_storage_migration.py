"""INFRA-2 object migration and credential-install safety contracts."""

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
MIGRATION = ROOT / "scripts" / "infra2_storage_migration.py"
INSTALLER = ROOT / "scripts" / "infra2_install_storage_credentials.py"
PRODUCTION_ENVIRONMENT = ROOT / ".env.production.example"
MIGRATION_ENVIRONMENT = ROOT / "infra" / "storage-migration" / "infra2.env.example"


def _migration() -> dict[str, Any]:
    return runpy.run_path(str(MIGRATION), run_name="infra2_storage_migration")


def _installer() -> dict[str, Any]:
    return runpy.run_path(str(INSTALLER), run_name="infra2_install_storage_credentials")


def _client_error(code: str, status: int, operation: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status}}, operation
    )


class _Paginator:
    def __init__(self, client: _FakeClient) -> None:
        self.client = client

    def paginate(self, *, Bucket: str) -> list[dict[str, object]]:  # noqa: N803
        assert Bucket == self.client.bucket
        return [
            {
                "Contents": [
                    {"Key": key, "Size": len(body)}
                    for key, (body, _, _, _) in sorted(self.client.objects.items())
                ]
            }
        ]


class _FakeClient:
    def __init__(
        self,
        *,
        bucket: str,
        objects: dict[str, tuple[bytes, str, str | None, str | None]] | None = None,
        anonymous: bool = False,
        kms_default: bool = False,
    ) -> None:
        self.bucket = bucket
        self.objects = objects or {}
        self.anonymous = anonymous
        self.kms_default = kms_default
        self.put_conditions: list[str | None] = []

    def head_bucket(self, *, Bucket: str) -> dict[str, object]:  # noqa: N803
        assert Bucket == self.bucket
        if self.anonymous:
            raise _client_error("AccessDenied", 403, "HeadBucket")
        return {}

    def get_paginator(self, operation: str) -> _Paginator:
        assert operation == "list_objects_v2"
        return _Paginator(self)

    def list_objects_v2(self, *, Bucket: str, **_: object) -> dict[str, object]:  # noqa: N803
        assert Bucket == self.bucket
        if self.anonymous:
            raise _client_error("AccessDenied", 403, "ListObjectsV2")
        return {"KeyCount": len(self.objects)}

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:  # noqa: N803
        assert Bucket == self.bucket
        if Key not in self.objects:
            raise _client_error("NoSuchKey", 404, "HeadObject")
        body, content_type, encryption, kms_key_id = self.objects[Key]
        return {
            "ContentLength": len(body),
            "ContentType": content_type,
            "ServerSideEncryption": encryption,
            "SSEKMSKeyId": kms_key_id,
        }

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:  # noqa: N803
        assert Bucket == self.bucket
        if self.anonymous:
            raise _client_error("AccessDenied", 403, "GetObject")
        metadata = self.head_object(Bucket=Bucket, Key=Key)
        return {**metadata, "Body": io.BytesIO(self.objects[Key][0])}

    def put_object(
        self,
        *,
        Bucket: str,  # noqa: N803
        Key: str,  # noqa: N803
        Body: bytes | io.BufferedReader,  # noqa: N803
        ContentType: str,  # noqa: N803
        IfNoneMatch: str | None = None,  # noqa: N803
    ) -> dict[str, object]:
        assert Bucket == self.bucket
        self.put_conditions.append(IfNoneMatch)
        if Key in self.objects and IfNoneMatch == "*":
            raise _client_error("PreconditionFailed", 412, "PutObject")
        value = Body if isinstance(Body, bytes) else Body.read()
        encryption = "aws:kms" if self.kms_default else None
        kms_key_id = "kms-test-key" if self.kms_default else None
        self.objects[Key] = (value, ContentType, encryption, kms_key_id)
        return {"ServerSideEncryption": encryption, "SSEKMSKeyId": kms_key_id}

    def delete_object(self, *, Bucket: str, Key: str) -> dict[str, object]:  # noqa: N803
        assert Bucket == self.bucket
        self.objects.pop(Key, None)
        return {}

    def copy_object(
        self,
        *,
        Bucket: str,  # noqa: N803
        Key: str,  # noqa: N803
        CopySource: dict[str, str],  # noqa: N803
    ) -> dict[str, object]:
        assert Bucket == self.bucket
        body, content_type, _, _ = self.objects[CopySource["Key"]]
        encryption = "aws:kms" if self.kms_default else None
        kms_key_id = "kms-test-key" if self.kms_default else None
        self.objects[Key] = (body, content_type, encryption, kms_key_id)
        return {}


class _FakeConfig:
    def __init__(self, client: _FakeClient, anonymous: _FakeClient | None = None) -> None:
        self.bucket = client.bucket
        self._client = client
        self._anonymous = anonymous

    def client(self) -> _FakeClient:
        return self._client

    def anonymous_client(self) -> _FakeClient:
        assert self._anonymous is not None
        return self._anonymous


def test_inventory_migration_resume_and_independent_compare(tmp_path: Path) -> None:
    functions = _migration()
    source_client = _FakeClient(
        bucket="source",
        objects={
            "catalogue-media/originals/a/original": (b"catalogue", "image/png", None, None),
            "originals/user/media/original": (b"private", "image/jpeg", None, None),
        },
    )
    target_client = _FakeClient(bucket="target", kms_default=True)
    source = _FakeConfig(source_client)
    target = _FakeConfig(target_client)
    source_manifest = tmp_path / "source.json"
    target_manifest = tmp_path / "target.json"
    migration_result = tmp_path / "migration.json"
    compare_result = tmp_path / "compare.json"
    work = tmp_path / "work"
    work.mkdir(mode=0o700)

    source_summary = functions["inventory"](source, source_manifest, workers=2)
    assert source_summary["object_count"] == 2
    first = functions["migrate"](
        source,
        source_manifest_path=source_manifest,
        target=target,
        result_path=migration_result,
        work_root=work,
        workers=2,
    )
    assert first["counts"]["copied-verified"] == 2
    assert target_client.put_conditions == ["*", "*"]

    second = functions["migrate"](
        source,
        source_manifest_path=source_manifest,
        target=target,
        result_path=migration_result,
        work_root=work,
        workers=2,
    )
    assert second["counts"]["verified-existing"] == 2
    assert target_client.put_conditions == ["*", "*"]

    functions["inventory"](target, target_manifest, workers=2)
    comparison = functions["compare_manifests"](source_manifest, target_manifest, compare_result)
    assert comparison["status"] == "verified"
    assert comparison["source_object_count"] == comparison["target_object_count"] == 2


def test_migration_refuses_mismatched_existing_target(tmp_path: Path) -> None:
    functions = _migration()
    key = "originals/user/media/original"
    source_client = _FakeClient(
        bucket="source", objects={key: (b"source", "image/png", None, None)}
    )
    target_client = _FakeClient(
        bucket="target", objects={key: (b"different", "image/png", "aws:kms", "kms-key")}
    )
    source_manifest = tmp_path / "source.json"
    functions["inventory"](_FakeConfig(source_client), source_manifest, workers=1)
    work = tmp_path / "work"
    work.mkdir(mode=0o700)

    with pytest.raises(functions["MigrationError"], match="target conflict"):
        functions["migrate"](
            _FakeConfig(source_client),
            _FakeConfig(target_client),
            source_manifest,
            tmp_path / "result.json",
            work,
            workers=1,
        )
    assert target_client.objects[key][0] == b"different"


def test_smoke_proves_private_kms_roundtrip_and_cleans_up() -> None:
    functions = _migration()
    authenticated = _FakeClient(bucket="target", kms_default=True)
    anonymous = _FakeClient(bucket="target", objects=authenticated.objects, anonymous=True)
    smoke_globals = functions["smoke"].__globals__

    def signed_roundtrip(
        client: _FakeClient, config: _FakeConfig, key: str, payload: bytes
    ) -> None:
        client.put_object(
            Bucket=config.bucket,
            Key=key,
            Body=payload,
            ContentType="application/octet-stream",
            IfNoneMatch="*",
        )

    smoke_globals["_signed_roundtrip"] = signed_roundtrip
    result = functions["smoke"](_FakeConfig(authenticated, anonymous))

    assert result["status"] == "verified"
    assert result["bucket_private"] is True
    assert result["copy_roundtrip"] is True
    assert result["kms_encryption"] is True
    assert result["signed_post_get"] is True
    assert result["temporary_object_deleted"] is True
    assert authenticated.objects == {}


def test_source_smoke_does_not_require_kms() -> None:
    functions = _migration()
    authenticated = _FakeClient(bucket="source")
    anonymous = _FakeClient(bucket="source", objects=authenticated.objects, anonymous=True)

    def signed_roundtrip(
        client: _FakeClient, config: _FakeConfig, key: str, payload: bytes
    ) -> None:
        client.put_object(
            Bucket=config.bucket,
            Key=key,
            Body=payload,
            ContentType="application/octet-stream",
            IfNoneMatch="*",
        )

    functions["smoke"].__globals__["_signed_roundtrip"] = signed_roundtrip
    result = functions["smoke"](_FakeConfig(authenticated, anonymous), require_kms=False)

    assert result["status"] == "verified"
    assert result["kms_encryption"] is False
    assert authenticated.objects == {}


def test_manifest_mismatch_reports_only_key_hashes(tmp_path: Path) -> None:
    functions = _migration()
    secret_key = "originals/private-user-id/private-media-id/original"
    base = {
        "format_version": 1,
        "created_at": "2026-10-07T00:00:00+00:00",
        "bucket": "source",
        "object_count": 1,
        "object_bytes": 1,
        "objects": [
            {
                "key": secret_key,
                "byte_size": 1,
                "sha256": "0" * 64,
                "content_type": "image/png",
            }
        ],
    }
    source = tmp_path / "source.json"
    target = tmp_path / "target.json"
    source.write_text(json.dumps(base), encoding="utf-8")
    source.chmod(0o600)
    target_value = {**base, "object_count": 0, "object_bytes": 0, "objects": []}
    target.write_text(json.dumps(target_value), encoding="utf-8")
    target.chmod(0o600)
    result = tmp_path / "result.json"

    with pytest.raises(functions["MigrationError"], match="do not match"):
        functions["compare_manifests"](source, target, result)
    rendered = result.read_text(encoding="utf-8")
    assert secret_key not in rendered
    assert functions["_key_id"](secret_key) in rendered


def test_interactive_installer_creates_owner_only_pair_without_replacement(tmp_path: Path) -> None:
    functions = _installer()
    tmp_path.chmod(0o700)
    functions["_install_pair"](
        tmp_path,
        b"access-key",
        b"secret-key",
        owner_uid=os.geteuid(),
        owner_gid=os.getegid(),
    )
    for name, value in (("s3_access_key", b"access-key"), ("s3_secret_key", b"secret-key")):
        path = tmp_path / name
        assert path.read_bytes() == value
        assert path.stat().st_mode & 0o777 == 0o600

    with pytest.raises(FileExistsError, match="rotation"):
        functions["_install_pair"](
            tmp_path,
            b"other-access",
            b"other-secret",
            owner_uid=os.geteuid(),
            owner_gid=os.getegid(),
        )


def test_source_credentials_use_separate_owner_only_files(tmp_path: Path) -> None:
    functions = _installer()
    tmp_path.chmod(0o700)
    functions["_install_pair"](
        tmp_path,
        b"source-access",
        b"source-secret",
        names=functions["PAIRS"]["source"],
        owner_uid=os.geteuid(),
        owner_gid=os.getegid(),
    )
    assert (tmp_path / "infra2_source_s3_access_key").read_bytes() == b"source-access"
    assert (tmp_path / "infra2_source_s3_secret_key").read_bytes() == b"source-secret"
    assert not (tmp_path / "s3_access_key").exists()


def test_manifest_requires_owner_only_evidence_file(tmp_path: Path) -> None:
    functions = _migration()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "format_version": 1,
                "object_count": 0,
                "object_bytes": 0,
                "objects": [],
            }
        ),
        encoding="utf-8",
    )
    manifest.chmod(0o644)
    with pytest.raises(functions["MigrationError"], match="owner-only"):
        functions["_load_manifest"](manifest)


def test_manifest_summary_exposes_only_known_namespace_aggregates(tmp_path: Path) -> None:
    functions = _migration()
    secret_key = "originals/private-user/private-media/original"
    client = _FakeClient(
        bucket="source",
        objects={
            secret_key: (b"private", "image/jpeg", None, None),
            "catalogue-media/derivatives/id/v1/thumbnail.webp": (
                b"catalogue",
                "image/webp",
                None,
                None,
            ),
        },
    )
    manifest = tmp_path / "manifest.json"
    functions["inventory"](_FakeConfig(client), manifest, workers=1)

    summary = functions["summarize_manifest"](manifest)

    assert summary["status"] == "summarized"
    assert summary["object_count"] == 2
    assert [row["name"] for row in summary["namespaces"]] == [
        "catalogue-media/derivatives",
        "originals",
    ]
    assert secret_key not in json.dumps(summary)


def test_post_freeze_listing_reconciliation_detects_drift(tmp_path: Path) -> None:
    functions = _migration()
    client = _FakeClient(
        bucket="source",
        objects={"originals/user/media/original": (b"one", "image/jpeg", None, None)},
    )
    config = _FakeConfig(client)
    manifest = tmp_path / "manifest.json"
    functions["inventory"](config, manifest, workers=1)

    assert functions["reconcile_listing"](config, manifest) == {
        "object_bytes": 3,
        "object_count": 1,
        "status": "listing-reconciled",
    }

    client.objects["exports/user/export.zip"] = (b"new", "application/zip", None, None)
    with pytest.raises(functions["MigrationError"], match="extra=1"):
        functions["reconcile_listing"](config, manifest)


def test_production_template_selects_private_yandex_target_and_keeps_feature_off() -> None:
    values = {
        name: value
        for line in PRODUCTION_ENVIRONMENT.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
        for name, value in [line.split("=", 1)]
    }
    assert values["SMC_S3_ENDPOINT_URL"] == "https://storage.yandexcloud.net"
    assert values["SMC_S3_PUBLIC_ENDPOINT_URL"] == "https://storage.yandexcloud.net"
    assert values["SMC_S3_REGION"] == "ru-central1"
    assert values["SMC_S3_BUCKET"] == "omaverstas-production-media"
    assert values["SMC_S3_ACCESS_KEY_FILE"] == "/run/secrets/s3_access_key"
    assert values["SMC_S3_SECRET_KEY_FILE"] == "/run/secrets/s3_secret_key"
    assert values["SMC_HOST_S3_ACCESS_KEY_FILE"] == "/etc/omaverstas/secrets/s3_access_key"
    assert values["SMC_HOST_S3_SECRET_KEY_FILE"] == "/etc/omaverstas/secrets/s3_secret_key"
    assert values["SMC_S3_MANAGE_BUCKET"] == "false"
    assert values["SMC_MESSAGING_EXCHANGE_ENABLED"] == "false"


def test_migration_template_uses_only_loopback_source_and_protected_secret_files() -> None:
    values = {
        name: value
        for line in MIGRATION_ENVIRONMENT.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
        for name, value in [line.split("=", 1)]
    }
    assert values["SMC_INFRA2_SOURCE_S3_ENDPOINT_URL"] == "http://127.0.0.1:13900"
    assert values["SMC_INFRA2_SOURCE_S3_BUCKET"] == "smc-private-media"
    assert values["SMC_S3_ENDPOINT_URL"] == "https://storage.yandexcloud.net"
    assert values["SMC_S3_BUCKET"] == "omaverstas-production-media"
    assert all(
        value.startswith("/etc/omaverstas/secrets/")
        for name, value in values.items()
        if name.endswith("_KEY_FILE")
    )
