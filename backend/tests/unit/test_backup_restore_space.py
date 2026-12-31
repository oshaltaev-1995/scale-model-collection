"""Verify scratch reclamation without touching an actual repository or database."""

from __future__ import annotations

import hashlib
import io
import json
import runpy
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

TOOL = Path(__file__).resolve().parents[3] / "infra/backup/backup_tool.py"


def _entry(root: Path, key: str, payload: bytes) -> dict[str, Any]:
    path = f"objects/{hashlib.sha256(key.encode()).hexdigest()}.blob"
    (root / path).write_bytes(payload)
    return {
        "logical_class": "bucket_object",
        "object_key": key,
        "path": path,
        "content_type": "image/webp",
        "byte_size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


@pytest.mark.parametrize("failure", ["none", "local", "remote", "mime", "upload"])
def test_restore_frees_blobs_incrementally_and_verifies_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    restore = runpy.run_path(str(TOOL))["restore_backup"]
    tool = restore.__globals__
    for key, value in {
        "SMC_RESTORE_DB_NAME": "restore_test",
        "SMC_RESTORE_S3_BUCKET": "restore-test",
        "SMC_RESTORE_CONFIRM": "RESTORE:restore_test:restore-test",
        "SMC_DB_NAME": "source_test",
        "SMC_S3_BUCKET": "source-test",
        "SMC_BACKUP_WORK_ROOT": str(tmp_path / "work"),
        "SMC_EXPECTED_ALEMBIC_REVISION": "schema",
        "SMC_RESTORE_DB_HOST": "restore-db",
        "SMC_RESTORE_DB_USER": "test",
    }.items():
        monkeypatch.setenv(key, value)

    calls: list[list[str]] = []
    files: dict[str, Path] = {}
    payloads = {"a": b"one", "b": b"two", "c": b"third"}
    counts = {"users": 0}

    def run(command: list[str], **_: Any) -> str:
        calls.append(command)
        if command[:2] == ["restic", "restore"]:
            root = Path(command[command.index("--target") + 1]) / "work" / "set"
            (root / "objects").mkdir(parents=True)
            (root / "COMPLETE").write_text("set")
            (root / "database.dump").write_bytes(b"dump")
            entries = [_entry(root, key, blob) for key, blob in payloads.items()]
            files.update({row["object_key"]: root / row["path"] for row in entries})
            manifest = {
                "format_version": 1,
                "backup_id": "set",
                "alembic_revision": "schema",
                "object_scope": "full_bucket",
                "objects": entries,
                "object_bytes": sum(map(len, payloads.values())),
                "database": {
                    "path": "database.dump",
                    "byte_size": 4,
                    "sha256": hashlib.sha256(b"dump").hexdigest(),
                    "counts": counts,
                },
            }
            (root / "manifest.json").write_text(json.dumps(manifest))
            if failure == "local":
                files["c"].write_bytes(b"wrong")
        return ""

    uploaded: dict[str, bytes] = {}

    def upload(source: Any, bucket: str, key: str, **kwargs: Any) -> None:
        assert bucket == "restore-test"
        assert kwargs["ExtraArgs"]["ContentType"] == "image/webp"
        assert {
            k for k, path in files.items() if path.exists()
        } == payloads.keys() - uploaded.keys()
        if failure == "upload" and key == "b":
            raise OSError("upload failed")
        uploaded[key] = source.read()

    def read(**kwargs: str) -> dict[str, Any]:
        assert all(not path.exists() for path in files.values())
        key = kwargs["Key"]
        return {
            "Body": io.BytesIO(b"bad" if failure == "remote" and key == "c" else uploaded[key]),
            "ContentType": "text/plain" if failure == "mime" and key == "c" else "image/webp",
        }

    client = MagicMock()
    client.list_objects_v2.return_value = {"KeyCount": 0}
    client.upload_fileobj.side_effect = upload
    client.get_object.side_effect = read
    connection = MagicMock()
    connection.return_value.__enter__.return_value.execute.side_effect = [
        MagicMock(fetchone=lambda: (0,)),
        MagicMock(fetchone=lambda: ("schema",)),
        MagicMock(fetchone=lambda: (counts,)),
        [],
    ]
    tool.update(
        _run=run,
        _s3=lambda **_: (client, "restore-test"),
        _restic_env=lambda: {},
        _secret=lambda _: "test",
        _pg_environment=lambda *_, **kw: ({}, tmp_path / "unused"),
        _db_connection=connection,
    )
    if failure == "none":
        assert restore("id")["status"] == "restored"
        assert uploaded == payloads
    else:
        reason = {
            "local": "checksum mismatch",
            "remote": "integrity check failed",
            "mime": "content type",
            "upload": "storage operation failed",
        }[failure]
        with pytest.raises(tool["BackupError"], match=reason):
            restore("id")
    assert calls[0] == ["restic", "check", "--read-data"]
    assert calls[1][:3] == ["restic", "restore", "id"] and "--verify" in calls[1]
    if failure == "local":
        connection.assert_not_called()
        client.upload_fileobj.assert_not_called()
    elif failure == "upload":
        assert uploaded == {"a": b"one"}
    else:
        assert client.get_object.call_count == len(payloads)
    assert not list((tmp_path / "work").iterdir())


@pytest.mark.parametrize("link", ["absolute", "relative", "directory", "file"])
def test_restore_accepts_only_canonical_regular_blobs(tmp_path: Path, link: str) -> None:
    tool = runpy.run_path(str(TOOL))
    verify = tool["_verify_files"]
    verify.__globals__["_run"] = lambda _: ""
    root = tmp_path / "scratch"
    (root / "objects").mkdir(parents=True)
    (root / "COMPLETE").write_text("set")
    (root / "database.dump").write_bytes(b"dump")
    entry = _entry(root, "a", b"one")
    outside = tmp_path / "outside"
    outside.write_bytes(b"one")
    if link == "directory":
        (root / "objects").rename(tmp_path / "another")
        (root / "objects").symlink_to(tmp_path / "another", target_is_directory=True)
    elif link == "file":
        (root / entry["path"]).unlink()
        (root / entry["path"]).symlink_to(outside)
    else:
        entry["path"] = str(outside) if link == "absolute" else "../outside"
    manifest = {
        "backup_id": "set",
        "database": {
            "path": "database.dump",
            "byte_size": 4,
            "sha256": hashlib.sha256(b"dump").hexdigest(),
        },
        "objects": [entry],
    }
    with pytest.raises(tool["BackupError"], match="object"):
        verify(root, manifest)
    assert outside.read_bytes() == b"one"


def test_empty_storage_and_shared_blob_are_supported(tmp_path: Path) -> None:
    upload = runpy.run_path(str(TOOL))["_upload_verified_blobs"]
    client = MagicMock()
    upload(tmp_path, [], client, "restore-test")
    client.upload_fileobj.assert_not_called()
    (tmp_path / "objects").mkdir()
    entry = _entry(tmp_path, "same", b"one")
    upload(
        tmp_path, [entry, {**entry, "logical_class": "private_original"}], client, "restore-test"
    )
    assert client.upload_fileobj.call_count == 2
    assert not (tmp_path / entry["path"]).exists()
