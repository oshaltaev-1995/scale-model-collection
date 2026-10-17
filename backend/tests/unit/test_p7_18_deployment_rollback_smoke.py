from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "p7_18_deployment_rollback_smoke",
    ROOT / "scripts" / "p7_18_deployment_rollback_smoke.py",
)
assert SPEC is not None and SPEC.loader is not None
smoke = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = smoke
SPEC.loader.exec_module(smoke)


def test_evidence_container_user_maps_rootless_daemon_owner() -> None:
    assert smoke.evidence_container_user(["name=seccomp", "name=rootless"]) == "0:0"


def test_evidence_container_user_preserves_host_identity_for_rootful(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(smoke.os, "getuid", lambda: 1234)
    monkeypatch.setattr(smoke.os, "getgid", lambda: 5678)

    assert smoke.evidence_container_user(["name=seccomp"]) == "1234:5678"
