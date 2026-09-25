"""Per-process worker identity-file health boundary."""

import stat
from pathlib import Path

import pytest

from scale_model_collection.worker import _remove_instance_file, _write_instance_file


def test_worker_instance_file_is_private_replaced_and_owner_scoped(tmp_path: Path) -> None:
    root = tmp_path
    target = root / "worker-id"
    _write_instance_file(str(target), "worker:first")
    assert target.read_text(encoding="utf-8") == "worker:first\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600

    _write_instance_file(str(target), "worker:replacement")
    _remove_instance_file(str(target), "worker:first")
    assert target.exists()
    _remove_instance_file(str(target), "worker:replacement")
    assert not target.exists()


def test_worker_instance_file_does_not_hide_invalid_parent(tmp_path: Path) -> None:
    parent = tmp_path / "not-a-directory"
    parent.write_text("x", encoding="utf-8")
    with pytest.raises(OSError):
        _write_instance_file(str(parent / "worker-id"), "worker")
