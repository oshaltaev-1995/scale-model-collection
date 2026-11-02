"""R7C internal transport and legacy-entry-point fences."""

from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_illustration_factory_cli import (
    enforce_r7c_candidate_boundary,
)
from scale_model_collection.r7_candidate_registration import R7C_REGISTRATION_VERSION
from scale_model_collection.r7_candidate_registration_cli import load_command


def _request() -> dict[str, object]:
    return {
        "catalogue_item_id": str(uuid4()),
        "content_kind": "prototype_illustration",
        "expected_item_facts_fingerprint": "11" * 32,
        "external_result_id": str(uuid4()),
        "factual_visual_qa_result_id": str(uuid4()),
        "generation_packet_id": str(uuid4()),
        "idempotency_key": str(uuid4()),
        "job_id": str(uuid4()),
        "operation_version": R7C_REGISTRATION_VERSION,
        "output_byte_size": 100,
        "output_checksum": "22" * 32,
        "output_media_type": "image/png",
        "prototype_granularity": "exact_modification",
        "qa_set_fingerprint": "33" * 32,
        "render_attempt_id": str(uuid4()),
        "rights_set_fingerprint": "44" * 32,
        "subject_identity_version_id": str(uuid4()),
        "technical_qa_result_id": str(uuid4()),
    }


def test_cli_request_allowlist_excludes_authority_and_storage(tmp_path) -> None:  # type: ignore[no-untyped-def]
    request = _request()
    path = tmp_path / "request.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    command = load_command(path, receipt_token="ephemeral-test-token")
    assert command.operation_version == R7C_REGISTRATION_VERSION
    assert not hasattr(command, "actor_id")
    assert not hasattr(command, "storage_key")

    request["actor_kind"] = "owner"
    path.write_text(json.dumps(request), encoding="utf-8")
    with pytest.raises(ValueError, match="allowlist"):
        load_command(path, receipt_token="ephemeral-test-token")


def test_historical_record_candidate_apply_is_fenced() -> None:
    with pytest.raises(SystemExit, match="smc-r7-register-candidate"):
        enforce_r7c_candidate_boundary(SimpleNamespace(command="record-candidate", apply=True))
    enforce_r7c_candidate_boundary(SimpleNamespace(command="record-candidate", apply=False))
    enforce_r7c_candidate_boundary(SimpleNamespace(command="metrics", apply=True))
