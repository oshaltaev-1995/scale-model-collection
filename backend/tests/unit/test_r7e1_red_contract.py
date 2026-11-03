"""Committed RED contract for R7E.1 closeout boundaries."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

import scale_model_collection.r7_rights_qa as rights_qa_module
from scale_model_collection.config import Settings
from scale_model_collection.r7_media_recovery import R7AttemptState, R7Conflict
from scale_model_collection.r7_models import R7ExternalResultReceipt, R7RenderAttempt
from scale_model_collection.r7_rights_qa import (
    R7_RIGHTS_POLICY_VERSION,
    R7CompleteAttemptCommand,
    R7EligibilityError,
    R7QaService,
    canonical_r7e_reference_checksum,
    validate_factual_findings,
)


def _reference_checksum(**changes: object) -> bytes:
    values: dict[str, object] = {
        "job_id": UUID("10000000-0000-0000-0000-000000000001"),
        "subject_identity_version_id": UUID("20000000-0000-0000-0000-000000000002"),
        "reference_key": "owner-reference",
        "source_identifier": "HTTPS://Example.TEST:443/Ref/Car",
        "canonical_source_identifier": "https://example.test/Ref/Car",
        "source_type": "url",
        "source_role": "generation_input",
        "author_publisher": "Fixture Publisher",
        "accessed_on": date(2026, 11, 3),
        "rights_metadata": {"licence": "cc-by-4.0"},
        "restrictions": [],
        "version": 1,
        "policy_version": R7_RIGHTS_POLICY_VERSION,
        "retained_asset_checksum": None,
        "retention_permission_reference": None,
    }
    values.update(changes)
    return canonical_r7e_reference_checksum(**values)  # type: ignore[arg-type]


def test_scoped_reference_checksum_binds_lineage_key_and_original_identifier() -> None:
    baseline = _reference_checksum()

    assert baseline != _reference_checksum(job_id=uuid4())
    assert baseline != _reference_checksum(subject_identity_version_id=uuid4())
    assert baseline != _reference_checksum(reference_key="another-reference")
    assert baseline != _reference_checksum(
        source_identifier="https://example.test:443/Ref/Car",
        canonical_source_identifier="https://example.test/Ref/Car",
    )


def test_one_positive_factual_finding_is_not_a_complete_pass_rubric() -> None:
    with pytest.raises(R7Conflict, match="factual_findings_incomplete"):
        validate_factual_findings(
            [{"code": "identity_consistent", "outcome": "pass", "detail": "partial fixture"}]
        )


@pytest.mark.asyncio
async def test_attempt_completion_rejects_another_attempt_result_before_transition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job_id, attempt_a_id, attempt_b_id = uuid4(), uuid4(), uuid4()
    result_b_id = uuid4()
    attempt_a = SimpleNamespace(
        id=attempt_a_id,
        job_id=job_id,
        state=R7AttemptState.QA_PENDING,
        lock_version=5,
        ordinal=1,
        attempt_ceiling=3,
        generation_packet_id=uuid4(),
    )
    result_b = SimpleNamespace(id=result_b_id, job_id=job_id, attempt_id=attempt_b_id)

    class Session:
        async def get(
            self,
            model: object,
            identity: UUID,
            *,
            with_for_update: bool = False,
        ) -> object | None:
            del identity, with_for_update
            if model is R7RenderAttempt:
                return attempt_a
            if model is R7ExternalResultReceipt:
                return result_b
            return None

    async def eligibility(*args: object, **kwargs: object) -> SimpleNamespace:
        del args, kwargs
        return SimpleNamespace(
            job=SimpleNamespace(id=job_id, authorization_reference="owner-r7e1"),
        )

    monkeypatch.setattr(rights_qa_module, "validate_r7_packet_eligibility", eligibility)
    service = R7QaService(
        SimpleNamespace(),
        Settings(
            database_url=SecretStr("postgresql+psycopg://smc_test:test@127.0.0.1/smc_r7e1_test")
        ),
    )
    service.repository.transition = AsyncMock(
        side_effect=AssertionError("database transition must not be reached")
    )

    with pytest.raises(R7EligibilityError, match="attempt_result_scope_invalid"):
        await service.complete_attempt(
            Session(),  # type: ignore[arg-type]
            actor=SimpleNamespace(),  # type: ignore[arg-type]
            command=R7CompleteAttemptCommand(
                job_id=job_id,
                attempt_id=attempt_a_id,
                external_result_id=result_b_id,
                technical_qa_result_id=uuid4(),
                factual_visual_qa_result_id=uuid4(),
                expected_version=5,
                idempotency_key=uuid4(),
                audit_correlation_id=uuid4(),
            ),
        )
