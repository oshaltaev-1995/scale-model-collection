import json
from pathlib import Path

import pytest

from scale_model_collection.deploy_safety import DeploySafetyError, FailureClass, recovery_decision
from scale_model_collection.release_ops import validate_record, write_record


def record() -> dict[str, str]:
    return {
        "release": "b" * 40,
        "previous_release": "a" * 40,
        "backend_image": f"registry.invalid/omaverstas/backend@sha256:{'1' * 64}",
        "edge_image": f"registry.invalid/omaverstas/edge@sha256:{'2' * 64}",
        "schema_before": "20261003_0040",
        "schema_after": "20261004_0041",
        "backup_reference": "restic-snapshot-id",
        "migration_risk": "REVERSIBLE",
        "readiness": "pass",
        "worker": "pass",
        "smoke": "pass",
        "outcome": "committed",
        "started_at": "2026-09-25T10:00:00+00:00",
        "finished_at": "2026-09-25T10:01:00+00:00",
    }


def test_recovery_decisions_do_not_restore_database_for_code_or_provider_failure() -> None:
    assert recovery_decision(FailureClass.READINESS).code_rollback is True
    assert recovery_decision(FailureClass.READINESS).database_restore is False
    provider = recovery_decision(FailureClass.PROVIDER)
    assert provider.code_rollback is False
    assert provider.database_restore is False


def test_recovery_decisions_distinguish_media_and_coherent_restore() -> None:
    derivative = recovery_decision(FailureClass.MEDIA_DERIVATIVE)
    assert derivative.action == "regenerate_derivative_from_verified_original"
    assert derivative.media_restore is False
    original = recovery_decision(FailureClass.MEDIA_ORIGINAL)
    assert original.media_restore is True
    disaster = recovery_decision(FailureClass.DATABASE_DATA_LOSS)
    assert disaster.database_restore is True
    assert disaster.media_restore is True


def test_release_record_requires_exact_sha_and_immutable_images() -> None:
    payload = record()
    assert validate_record(payload) == payload
    payload["backend_image"] = "registry.invalid/omaverstas/backend:latest"
    with pytest.raises(DeploySafetyError, match="immutable"):
        validate_record(payload)


def test_release_record_rejects_extra_or_secret_like_content() -> None:
    payload = record()
    payload["password"] = "not-allowed"
    with pytest.raises(DeploySafetyError, match="allowlist"):
        validate_record(payload)
    payload = record()
    payload["backup_reference"] = "secret-value"
    with pytest.raises(DeploySafetyError, match="secret-like"):
        validate_record(payload)


def test_release_record_is_written_atomically_and_owner_only(tmp_path: Path) -> None:
    target = tmp_path / "deployments" / "release.json"
    write_record(target, record())
    assert json.loads(target.read_text(encoding="utf-8"))["outcome"] == "committed"
    assert target.stat().st_mode & 0o777 == 0o600


def test_release_record_requires_absolute_output_path() -> None:
    with pytest.raises(DeploySafetyError, match="absolute"):
        write_record(Path("relative.json"), record())
