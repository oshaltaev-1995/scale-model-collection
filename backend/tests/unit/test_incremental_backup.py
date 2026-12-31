"""Integrity, recovery and retention gates for the production backup operator."""

from __future__ import annotations

import io
import json
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

TOOL = Path(__file__).resolve().parents[3] / "infra/backup/backup_tool.py"


@pytest.fixture
def tool() -> dict[str, Any]:
    namespace: dict[str, Any] = runpy.run_path(str(TOOL))["create_backup"].__globals__
    return namespace


def test_http_date_matches_fractional_inventory_date(tmp_path: Path, tool: dict[str, Any]) -> None:
    modified = datetime(2026, 12, 31, 1, 2, 3, 445000, tzinfo=UTC)
    client = MagicMock()
    row = {"Key": "asset", "Size": 3, "LastModified": modified, "ETag": '"opaque"'}
    pages = client.get_paginator.return_value.paginate
    pages.return_value = [{"Contents": [row], "IsTruncated": False}]
    token = tool["_inventory"](client, "photos")["asset"]
    assert token["modified"] == modified.isoformat()
    client.get_object.return_value = {
        "ETag": row["ETag"],
        "LastModified": modified.replace(microsecond=0),
        "Body": io.BytesIO(b"abc"),
    }
    destination = tmp_path / "a.blob"
    tool["_download_object"](client, "photos", "asset", destination, expected=token)
    client.get_object.assert_called_once_with(Bucket="photos", Key="asset", IfMatch='"opaque"')
    assert destination.read_bytes() == b"abc"
    for update in (
        {"LastModified": modified + timedelta(seconds=1)},
        {"ETag": '"other"'},
        {"Body": io.BytesIO(b"ab")},
    ):
        client.get_object.return_value = {**row, "Body": io.BytesIO(b"abc"), **update}
        with pytest.raises(tool["BackupError"], match="changed during download"):
            tool["_download_object"](client, "photos", "asset", tmp_path / "b.blob", expected=token)
        assert not (tmp_path / "b.blob").exists()
        assert not (tmp_path / "b.partial").exists()
    for pages.return_value in (
        [],
        [{"IsTruncated": True}],
        [{"Contents": [row, row], "IsTruncated": False}],
    ):
        with pytest.raises(tool["BackupError"]):
            tool["_inventory"](client, "photos")


def test_reuse_needs_exact_positive_proof_and_unmodified_tree(tool: dict[str, Any]) -> None:
    path = "/work/20-objects-v1/objects/old.blob"
    confirmed = {"message_type": "verbose_status", "action": "unchanged", "item": path}
    summary = {
        "message_type": "summary",
        "snapshot_id": "new",
        "total_files_processed": 4,
        "files_unmodified": 1,
    }
    stats = {"message_type": "statistics", "source_snapshot": "old", "target_snapshot": "new"}
    tool["_run"] = MagicMock(return_value=json.dumps(stats))

    def verify(*events: dict[str, Any]) -> None:
        tool["_verify_reuse"]("\n".join(map(json.dumps, events)), {path}, 4, "old", "new", {})

    verify(confirmed, summary)
    for event in ({"action": "new"}, {"item": path + "1"}):
        with pytest.raises(tool["BackupError"]):
            verify({**confirmed, **event}, summary)
    for diff in (
        [],
        [{"message_type": "change", "path": path}, stats],
        [{**stats, "source_snapshot": "other"}],
    ):
        tool["_run"].return_value = "\n".join(map(json.dumps, diff))
        with pytest.raises(tool["BackupError"]):
            verify(confirmed, summary)


def test_latest_ignores_pending_and_unrelated_snapshots(tool: dict[str, Any]) -> None:
    good = {
        "hostname": "omaverstas-production",
        "tags": ["p7.13"],
        "id": "good",
        "time": "2026-12-29T00:00:00Z",
    }
    newer = {**good, "id": "newer", "time": "2026-12-30T00:00:00Z"}
    snapshots = [
        {**newer, "tags": ["oma-pending"]},
        {**newer, "hostname": "different"},
        {**newer, "tags": ["p7.13", "oma-pending"]},
    ]
    tool["_restic_snapshots"] = lambda _: snapshots
    with pytest.raises(tool["BackupError"]):
        tool["_latest_verified"]({})
    snapshots.append(good)
    assert tool["_latest_verified"]({}) == "good"


def test_rotation_failure_stays_visible_and_preserves_checked_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: dict[str, Any]
) -> None:
    path = tmp_path / "latest.json"
    (tmp_path / "latest.json.partial").write_text("interrupted")
    monkeypatch.setenv("SMC_BACKUP_STATUS_FILE", str(path))
    monkeypatch.delenv("SMC_BACKUP_DEFER_RETENTION", raising=False)
    status = {"snapshot_id": "checked", "status": "verified"}
    tool["_retain"] = MagicMock(side_effect=tool["BackupError"]("interrupted"))
    with pytest.raises(tool["BackupError"], match="interrupted"):
        tool["_publish_status"]({}, status, prune=True)
    assert json.loads(path.read_text()) == {**status, "status": "rotation_pending"}
    tool["_retain"].side_effect = None
    snapshots = [
        {"id": "checked"},
        {"id": "other", "hostname": "omaverstas-production", "tags": ["oma-pending"]},
    ]
    tool["_restic_snapshots"] = lambda _: snapshots
    with pytest.raises(tool["BackupError"], match="operator review"):
        tool["_publish_status"]({}, status, prune=False)
    assert json.loads(path.read_text())["status"] == "review_pending"
    snapshots.pop()
    tool["_publish_status"]({}, status, prune=False)
    assert json.loads(path.read_text()) == status


def test_restore_prefix_groups_cover_each_key_once(tool: dict[str, Any]) -> None:
    rows = [{"object_key": str(i), "byte_size": i % 5 + 1} for i in range(500)]
    groups = list(tool["_restore_groups"](rows, 32))
    assert len(groups) > 1
    found: list[int] = []
    for prefix, batch in groups:
        assert sum(item["byte_size"] for item in batch) <= 32
        assert all(tool["_blob_name"](item["object_key"]).startswith(prefix) for item in batch)
        found.extend(int(item["object_key"]) for item in batch)
    assert sorted(found) == list(range(500))
