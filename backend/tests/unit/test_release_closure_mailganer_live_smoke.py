"""Tests for the bounded host-side Mailganer live-smoke runner."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "release_closure_mailganer_live_smoke.py"
SPEC = importlib.util.spec_from_file_location("release_closure_mailganer_live_smoke", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
assert isinstance(runner, ModuleType)
SPEC.loader.exec_module(runner)

IMAGE = "ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:" + "a" * 64


def test_operator_inputs_require_exact_image_and_bounded_recipient() -> None:
    assert runner._validate_operator_inputs(IMAGE, "operator@example.com") == (
        "operator@example.com"
    )
    with pytest.raises(ValueError, match="immutable"):
        runner._validate_operator_inputs("backend:latest", "operator@example.com")
    with pytest.raises(ValueError, match="recipient"):
        runner._validate_operator_inputs(IMAGE, " operator@example.com ")


def test_secret_writer_is_exclusive_and_owner_only(tmp_path: Path) -> None:
    target = runner._write_secret(tmp_path, "secret", "synthetic")
    assert target.read_text() == "synthetic"
    assert target.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        runner._write_secret(tmp_path, "secret", "replacement")
