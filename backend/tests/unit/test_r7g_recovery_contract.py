"""R7G RED-first contract for bounded manifests and durable recovery.

The independently accepted R7F.1 base has compensation event headers, but it does not retain
per-target recovery facts and has no deterministic dry-run/execution manifest.  These tests are
committed before implementation so the missing operational-safety boundary remains reviewable.
"""

from __future__ import annotations

from dataclasses import replace
from importlib import import_module
from pathlib import Path
from uuid import UUID, uuid4

import pytest


def _module():  # type: ignore[no-untyped-def]
    return import_module("scale_model_collection.r7_recovery")


def _subject(index: int = 1) -> dict[str, object]:
    suffix = f"{index:012x}"
    return {
        "subject_key": f"  OMA   subject {index:02d}  ",
        "catalogue_item_id": f"10000000-0000-0000-0000-{suffix}",
        "job_id": f"20000000-0000-0000-0000-{suffix}",
        "subject_identity_version_id": f"30000000-0000-0000-0000-{suffix}",
        "candidate_registration_id": f"40000000-0000-0000-0000-{suffix}",
        "expected_item_facts_fingerprint": f"{index:064x}",
        "expected_packet_fingerprint": f"{index + 1:064x}",
        "expected_rights_fingerprint": f"{index + 2:064x}",
        "expected_qa_fingerprint": f"{index + 3:064x}",
        "expected_result_fingerprint": f"{index + 4:064x}",
        "operation_kind": "cleanup_rejected_candidate",
        "committed_boundary": "database_and_storage",
    }


def _manifest(subjects: list[dict[str, object]]) -> dict[str, object]:
    return {
        "version": "r7g-manifest-v1",
        "idempotency_key": str(uuid4()),
        "owner_user_id": str(uuid4()),
        "owner_authorization_reference": "owner-r7g:test-exact-intent",
        "extended_batch_authorization_reference": None,
        "attempt_ceiling": 3,
        "timeout_policy": "bounded-15m-v1",
        "recovery_intent": "exact-recorded-objects-v1",
        "subjects": subjects,
    }


def test_manifest_is_versioned_strict_normalized_and_byte_deterministic() -> None:
    module = _module()
    payload = _manifest([_subject(2), _subject(1)])

    first = module.parse_recovery_manifest(payload)
    second = module.parse_recovery_manifest(
        {**payload, "subjects": list(reversed(payload["subjects"]))}
    )

    assert module.R7G_MANIFEST_VERSION == "r7g-manifest-v1"
    assert module.R7G_DRY_RUN_PLAN_VERSION == "r7g-dry-run-plan-v1"
    assert [entry.subject_key for entry in first.subjects] == [
        "oma subject 01",
        "oma subject 02",
    ]
    assert module.canonical_manifest_bytes(first) == module.canonical_manifest_bytes(second)
    assert module.manifest_fingerprint(first) == module.manifest_fingerprint(second)

    with pytest.raises(module.R7RecoveryError, match="manifest_fields_invalid"):
        module.parse_recovery_manifest({**payload, "storage_key": "forbidden/key"})
    with pytest.raises(module.R7RecoveryError, match="manifest_version_unsupported"):
        module.parse_recovery_manifest({**payload, "version": "r7g-manifest-v999"})


def test_manifest_default_extended_and_hard_limits_are_fail_closed() -> None:
    module = _module()

    assert (
        len(module.parse_recovery_manifest(_manifest([_subject(i) for i in range(1, 11)])).subjects)
        == 10
    )

    eleven = _manifest([_subject(i) for i in range(1, 12)])
    with pytest.raises(module.R7RecoveryError, match="extended_batch_authorization_required"):
        module.parse_recovery_manifest(eleven)
    eleven["extended_batch_authorization_reference"] = "owner-r7g-extended:test"
    assert len(module.parse_recovery_manifest(eleven).subjects) == 11

    twenty_six = _manifest([_subject(i) for i in range(1, 27)])
    twenty_six["extended_batch_authorization_reference"] = "owner-r7g-extended:test"
    with pytest.raises(module.R7RecoveryError, match="manifest_subject_limit_exceeded"):
        module.parse_recovery_manifest(twenty_six)


def test_manifest_rejects_duplicate_conflicting_and_changed_idempotent_facts() -> None:
    module = _module()
    duplicate = _subject()
    with pytest.raises(module.R7RecoveryError, match="manifest_subject_duplicate"):
        module.parse_recovery_manifest(_manifest([duplicate, dict(duplicate)]))

    parsed = module.parse_recovery_manifest(_manifest([duplicate]))
    changed = replace(
        parsed.subjects[0],
        expected_result_fingerprint=b"z" * 32,
    )
    with pytest.raises(module.R7RecoveryError, match="manifest_idempotency_conflict"):
        module.assert_manifest_replay_exact(parsed, replace(parsed, subjects=(changed,)))


def test_dry_run_plan_is_sanitized_and_never_a_mutation_authorization() -> None:
    module = _module()
    manifest = module.parse_recovery_manifest(_manifest([_subject()]))
    evaluation = module.R7DryRunSubjectEvaluation(
        subject=manifest.subjects[0],
        planned_stage="would_clean",
        reason_code="eligible_for_cleanup",
        target_count=4,
        residual_count=0,
    )

    plan = module.build_dry_run_plan(manifest, (evaluation,))
    rendered = module.canonical_dry_run_plan_bytes(plan)

    assert rendered == module.canonical_dry_run_plan_bytes(
        module.build_dry_run_plan(manifest, (evaluation,))
    )
    assert plan.aggregate_status == "ready"
    assert plan.would_clean == 1
    assert plan.mutation_authorization is None
    assert b"storage_key" not in rendered
    assert b"credential" not in rendered
    assert b"signed_url" not in rendered


def test_blocked_dry_run_never_reports_aggregate_success() -> None:
    module = _module()
    manifest = module.parse_recovery_manifest(_manifest([_subject()]))
    evaluation = module.R7DryRunSubjectEvaluation(
        subject=manifest.subjects[0],
        planned_stage="would_block",
        reason_code="processor_compatibility_mismatch",
        target_count=4,
        residual_count=4,
    )

    plan = module.build_dry_run_plan(manifest, (evaluation,))

    assert plan.aggregate_status == "blocked"
    assert plan.would_block == 1
    assert plan.would_clean == 0


def test_processor_compatibility_fingerprint_is_explicit_and_version_bound() -> None:
    module = _module()

    first = module.processor_compatibility_fingerprint(processor_version="processor-a")
    assert len(first) == 32
    assert first == module.processor_compatibility_fingerprint(processor_version="processor-a")
    assert first != module.processor_compatibility_fingerprint(processor_version="processor-b")


def test_recovery_binds_illustration_parameters_and_wordmark_bytes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    media = import_module("scale_model_collection.media_processing")
    fingerprint = _module().processor_compatibility_fingerprint
    expected = fingerprint()
    for setting, replacement in (
        ("ILLUSTRATION_QUALITY", 74),
        ("ILLUSTRATION_METHOD", 1),
        ("ILLUSTRATION_MARK_POSITION", (0.5, 0.5)),
        ("ILLUSTRATION_MARK_ALPHA", 0.8),
        ("ILLUSTRATION_MARK_SCALE", 8),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(media, setting, replacement)
            assert fingerprint() != expected, setting
    with monkeypatch.context() as patch:
        patch.setitem(media.ILLUSTRATION_BOUNDS, "detail", (1024, 600))
        assert fingerprint() != expected

    # Moving identical artwork is harmless. Replacing it at the same path isn't.
    mark = tmp_path / "copy.png"
    mark.write_bytes(media.ILLUSTRATION_MARK.read_bytes())
    monkeypatch.setattr(media, "ILLUSTRATION_MARK", mark)
    assert fingerprint() == expected
    mark.write_bytes(b"changed artwork")
    assert fingerprint() != expected


def test_exact_target_identity_contains_no_zero_uuid_or_wildcard() -> None:
    module = _module()
    valid = module.R7ExactTargetIdentity(
        operation_id=uuid4(),
        registration_id=uuid4(),
        catalogue_media_id=uuid4(),
        ordinal=1,
        target_kind="catalogue_original",
        protected_object_reference="exact/object",
        expected_checksum=b"c" * 32,
        expected_byte_size=42,
        expected_media_type="image/jpeg",
    )
    assert len(module.exact_target_fingerprint(valid)) == 32

    for value in ("prefix/*", "prefix/", "*"):
        with pytest.raises(module.R7RecoveryError, match="target_reference_invalid"):
            module.exact_target_fingerprint(replace(valid, protected_object_reference=value))
    with pytest.raises(module.R7RecoveryError, match="target_identity_invalid"):
        module.exact_target_fingerprint(replace(valid, operation_id=UUID(int=0)))
