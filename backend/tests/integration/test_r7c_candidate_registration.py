"""R7C provider-neutral candidate registration and CatalogueMedia convergence."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import os
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from types import ModuleType, SimpleNamespace
from uuid import UUID, uuid4

import pytest
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, func, select, text
from sqlalchemy.engine import ExceptionContext
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _actor, _owner_and_item, _transition

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media import catalogue_media_keys
from scale_model_collection.catalogue_media_review import (
    item_facts_fingerprint,
    public_rows_from_cohort_publications,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    User,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptState,
    R7AuthorityKind,
    R7CreateJobCommand,
    R7ExternalResultQuarantineOutcome,
    R7ExternalResultState,
    R7FoundationRepository,
    R7HandoffDispatchOutcome,
    R7HandoffState,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CandidateRegistrationStageEvent,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7GenerationPacketReference,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7RightsDisposition,
    R7SourceReferenceVersion,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_rights_qa import (
    R7_FACTUAL_QA_RULESET_VERSION,
    R7_OWNER_POLICY_CAPABILITY,
    R7_QA_TOOL_VERSION,
    R7_RIGHTS_POLICY_VERSION,
    R7_TECHNICAL_QA_RULESET_VERSION,
    R7_TEST_STUB_MODEL_VERSION,
    canonical_r7e_disposition_fingerprint,
    canonical_r7e_reference_checksum,
)
from scale_model_collection.storage import (
    ObjectStorage,
    S3ObjectStorage,
    StorageError,
    StorageNotFound,
)

pytest_plugins = ("tests.integration.test_r7_foundation",)


class FailTemporaryDeleteOnceStorage(MemoryStorage):
    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    async def delete(self, *, key: str) -> None:
        if key.startswith("r7-results/") and not self.failed:
            self.failed = True
            raise StorageError("synthetic exact-key cleanup interruption")
        await super().delete(key=key)


@pytest.fixture
def r7c_api() -> ModuleType:
    """Import at test time so the exact-base RED suite records the missing executor."""

    try:
        return importlib.import_module("scale_model_collection.r7_candidate_registration")
    except ModuleNotFoundError:
        pytest.fail("R7C durable candidate-registration executor is missing on the accepted base")


@pytest.fixture
def r7c_settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7c-test-worker",
        worker_lease_seconds=10,
    )


def _jpeg(colour: str = "#a65a44") -> bytes:
    image = Image.new("RGB", (120, 80), colour)
    output = BytesIO()
    image.save(output, format="JPEG")
    return output.getvalue()


async def _r7c_graph(
    database: Database,
    api: ModuleType,
    storage: ObjectStorage | MemoryStorage,
    *,
    body: bytes | None = None,
    rights_disposition: str = "allowed",
    technical_outcome: str = "pass",
    factual_outcome: str = "pass",
    reference_rights: tuple[tuple[str, str | None], ...] = (("public-domain", None),),
    owner_id: UUID | None = None,
    catalogue_item_id: UUID | None = None,
) -> SimpleNamespace:
    assert reference_rights
    body = body or _jpeg()
    checksum = hashlib.sha256(body).digest()
    receipt_token = f"synthetic-receipt-{uuid4()}"
    if owner_id is None and catalogue_item_id is not None:
        raise ValueError("catalogue_item_id requires the exact existing owner_id")
    if owner_id is None:
        owner_id, item_id = await _owner_and_item(database)
    elif catalogue_item_id is None:
        async with database.sessions.begin() as session:
            mutations = CatalogueMutationService(session)
            manufacturer = await mutations.create_manufacturer(f"R7 maker {uuid4()}")
            created_item = await mutations.create_item(
                manufacturer_id=manufacturer.id,
                name=f"R7 synthetic item {uuid4()}",
            )
            item_id = created_item.id
    else:
        item_id = catalogue_item_id
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        original_item_name = item.name
        facts = item_facts_fingerprint(item)

    actors: dict[R7OperationKind, R7OperationActor] = {}
    actor_specs = {
        R7OperationKind.JOB_CREATE: (R7ActorKind.USER, R7AuthorityKind.OWNER, owner_id, None),
        R7OperationKind.JOB_TRANSITION: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.SUBJECT_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.SOURCE_REFERENCE_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.RIGHTS_DISPOSITION_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.PACKET_RECORD: (
            R7ActorKind.USER,
            R7AuthorityKind.OWNER,
            owner_id,
            None,
        ),
        R7OperationKind.HANDOFF_TRANSITION: (
            R7ActorKind.SERVICE,
            R7AuthorityKind.BOUNDED_SERVICE,
            None,
            "r7-orchestrator",
        ),
        R7OperationKind.ATTEMPT_TRANSITION: (
            R7ActorKind.SERVICE,
            R7AuthorityKind.BOUNDED_SERVICE,
            None,
            "r7-orchestrator",
        ),
        R7OperationKind.RESULT_TRANSITION: (
            R7ActorKind.WORKER,
            R7AuthorityKind.BOUNDED_WORKER,
            None,
            "r7-ingress-worker",
        ),
        R7OperationKind.TECHNICAL_QA_RECORD: (
            R7ActorKind.WORKER,
            R7AuthorityKind.BOUNDED_WORKER,
            None,
            "r7-ingress-worker",
        ),
        R7OperationKind.FACTUAL_QA_RECORD: (
            R7ActorKind.WORKER,
            R7AuthorityKind.BOUNDED_WORKER,
            None,
            "r7-ingress-worker",
        ),
    }
    for operation, (kind, authority, user_id, identity) in actor_specs.items():
        actors[operation] = await _actor(
            database,
            actor_kind=kind,
            authority_kind=authority,
            operation_kind=operation,
            user_id=user_id,
            identity=identity,
        )
    service_job_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )

    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        create_actor = await session.get(R7OperationActor, actors[R7OperationKind.JOB_CREATE].id)
        owner_job_actor = await session.get(
            R7OperationActor, actors[R7OperationKind.JOB_TRANSITION].id
        )
        service_job = await session.get(R7OperationActor, service_job_actor.id)
        assert create_actor is not None and owner_job_actor is not None and service_job is not None
        job = (
            await repository.create_job(
                session,
                actor=create_actor,
                command=R7CreateJobCommand(
                    catalogue_item_id=item_id,
                    authorized_owner_user_id=owner_id,
                    idempotency_key=uuid4(),
                    manifest_version="r7c-test-v1",
                    manifest_fingerprint=b"m" * 32,
                    authorization_reference=f"owner-r7c-intent:{owner_id}",
                    authorization_fingerprint=b"a" * 32,
                    expected_item_facts_fingerprint=facts,
                    attempt_ceiling=3,
                    request_fingerprint=b"j" * 32,
                    audit_correlation_id=uuid4(),
                ),
            )
        ).resource
        await repository.transition(
            session,
            actor=owner_job_actor,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.DRAFT,
                target=R7JobState.READY,
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=service_job,
            request=_transition(
                operation=R7OperationKind.JOB_TRANSITION,
                resource=R7ResourceKind.JOB,
                job_id=job.id,
                resource_id=job.id,
                current=R7JobState.READY,
                target=R7JobState.RUNNING,
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )

        subject = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="R7C synthetic subject",
            granularity="exact_modification",
            facts_fingerprint=facts,
            identity_fingerprint=b"i" * 32,
            identity_json={"name": "R7C synthetic subject"},
            created_by_actor_id=actors[R7OperationKind.SUBJECT_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])
        packet_json = {
            "content_kind": "prototype_illustration",
            "prototype_granularity": "exact_modification",
            "rendering_instructions": {
                "instruction": "Render a synthetic exact modification.",
                "negative_constraints": ["no text", "no people"],
                "view": "front_three_quarter",
                "background": "transparent",
            },
            "output_constraints": {
                "allowed_media_types": ["image/jpeg", "image/png", "image/webp"],
                "max_bytes": 20_000_000,
                "max_width": 8192,
                "max_height": 8192,
            },
        }
        packet = R7GenerationPacket(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=canonical_sha256(packet_json),
            instruction_checksum=canonical_sha256(packet_json["rendering_instructions"]),
            transformation_description="Synthetic R7C packet.",
            sanitized_for_provider=True,
            packet_json=packet_json,
            created_by_actor_id=actors[R7OperationKind.PACKET_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])
        reference_rows: list[tuple[int, R7SourceReferenceVersion, R7RightsDisposition]] = []
        for ordinal, (licence, attribution_text) in enumerate(reference_rights, start=1):
            source_identifier = f"https://example.test/r7c-reference-{ordinal}"
            reference_key = f"r7c-reference-{uuid4()}"
            source_checksum = canonical_r7e_reference_checksum(
                job_id=job.id,
                subject_identity_version_id=subject.id,
                reference_key=reference_key,
                source_identifier=source_identifier,
                canonical_source_identifier=source_identifier,
                source_type="url",
                source_role="generation_input",
                author_publisher="Synthetic fixture",
                accessed_on=date(2026, 11, 2),
                rights_metadata={"licence": licence},
                restrictions=[],
                version=1,
                policy_version=R7_RIGHTS_POLICY_VERSION,
                retained_asset_checksum=None,
                retention_permission_reference=None,
            )
            source = R7SourceReferenceVersion(
                schema_version=2,
                job_id=job.id,
                subject_identity_version_id=subject.id,
                reference_key=reference_key,
                version_number=1,
                source_identifier=source_identifier,
                canonical_source_identifier=source_identifier,
                source_type="url",
                source_role="generation_input",
                author_publisher="Synthetic fixture",
                accessed_on=date(2026, 11, 2),
                rights_metadata_json={"licence": licence},
                restrictions_json=[],
                reference_record_checksum=source_checksum,
                retained_asset_allowed=False,
                policy_version=R7_RIGHTS_POLICY_VERSION,
                created_by_actor_id=actors[R7OperationKind.SOURCE_REFERENCE_RECORD].id,
                audit_correlation_id=uuid4(),
            )
            session.add(source)
            await session.flush([source])
            rights_decided_at = datetime.now(UTC)
            attribution_required = licence == "cc-by-4.0"
            rights_fingerprint = canonical_r7e_disposition_fingerprint(
                source_reference_id=source.id,
                source_reference_checksum=source.reference_record_checksum,
                version=1,
                disposition="allowed",
                restrictions=(),
                licence_policy_identifier=licence,
                attribution_required=attribution_required,
                attribution_text=attribution_text,
                transformation_use="generation_and_transformation",
                decision_authority="owner",
                decision_capability=R7_OWNER_POLICY_CAPABILITY,
                decision_reference="synthetic-owner-decision",
                decided_at=rights_decided_at,
                policy_version=R7_RIGHTS_POLICY_VERSION,
            )
            rights = R7RightsDisposition(
                source_reference_version_id=source.id,
                version_number=1,
                disposition="allowed",
                restrictions_json=[],
                source_reference_checksum=source.reference_record_checksum,
                policy_version=R7_RIGHTS_POLICY_VERSION,
                licence_policy_identifier=licence,
                attribution_required=attribution_required,
                attribution_text=attribution_text,
                transformation_use="generation_and_transformation",
                decision_capability=R7_OWNER_POLICY_CAPABILITY,
                decision_authority="owner",
                decision_authority_user_id=owner_id,
                decision_reference="synthetic-owner-decision",
                decided_at=rights_decided_at,
                disposition_fingerprint=rights_fingerprint,
                created_by_actor_id=actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
                audit_correlation_id=uuid4(),
            )
            session.add(rights)
            await session.flush([rights])
            reference_rows.append((ordinal, source, rights))
        membership_correlation = uuid4()
        session.add_all(
            [
                R7GenerationPacketReference(
                    packet_id=packet.id,
                    source_reference_version_id=source.id,
                    rights_disposition_id=rights.id,
                    ordinal=ordinal,
                    created_by_actor_id=actors[R7OperationKind.PACKET_RECORD].id,
                    audit_correlation_id=membership_correlation,
                )
                for ordinal, source, rights in reference_rows
            ]
        )
        await session.flush()
        packet_actor = await session.get(R7OperationActor, actors[R7OperationKind.PACKET_RECORD].id)
        assert packet_actor is not None
        await repository.seal_generation_packet(
            session,
            actor=packet_actor,
            job_id=job.id,
            packet_id=packet.id,
            audit_correlation_id=membership_correlation,
        )

        attempt = R7RenderAttempt(
            job_id=job.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            ordinal=1,
            attempt_ceiling=job.attempt_ceiling,
            packet_checksum=packet.packet_checksum,
            state=R7AttemptState.PREPARED,
            request_fingerprint=b"a" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=actors[R7OperationKind.ATTEMPT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(attempt)
        await session.flush([attempt])
        handoff = R7RenderHandoff(
            job_id=job.id,
            attempt_id=attempt.id,
            generation_packet_id=packet.id,
            idempotency_key=uuid4(),
            provider="synthetic-metadata",
            model="synthetic-model",
            model_version="v1",
            handoff_mode="interactive",
            expected_packet_checksum=packet.packet_checksum,
            deadline_at=datetime.now(UTC) + timedelta(hours=1),
            state=R7HandoffState.PREPARED,
            request_fingerprint=b"h" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=actors[R7OperationKind.HANDOFF_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff)
        await session.flush([handoff])
        result = R7ExternalResultReceipt(
            job_id=job.id,
            attempt_id=attempt.id,
            handoff_id=handoff.id,
            idempotency_key=uuid4(),
            provider_result_reference="synthetic:r7c",
            output_checksum=checksum,
            byte_size=len(body),
            media_type="image/jpeg",
            width=120,
            height=80,
            received_at=datetime.now(UTC),
            state=R7ExternalResultState.RECEIVED,
            request_fingerprint=b"r" * 32,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=actors[R7OperationKind.RESULT_TRANSITION].id,
            audit_correlation_id=uuid4(),
        )
        session.add(result)
        await session.flush([result])

        receipt = api.r7_temporary_receipt_fingerprint(
            job_id=job.id,
            external_result_id=result.id,
            output_checksum=checksum,
            byte_size=len(body),
            media_type="image/jpeg",
            receipt_token=receipt_token,
        )
        handoff_actor = await session.get(
            R7OperationActor, actors[R7OperationKind.HANDOFF_TRANSITION].id
        )
        result_actor = await session.get(
            R7OperationActor, actors[R7OperationKind.RESULT_TRANSITION].id
        )
        attempt_actor = await session.get(
            R7OperationActor, actors[R7OperationKind.ATTEMPT_TRANSITION].id
        )
        assert handoff_actor is not None and result_actor is not None and attempt_actor is not None
        await repository.transition(
            session,
            actor=handoff_actor,
            request=_transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=job.id,
                resource_id=handoff.id,
                current=R7HandoffState.PREPARED,
                target=R7HandoffState.DISPATCHED,
                version=1,
                authorization_reference=job.authorization_reference,
                outcome=R7HandoffDispatchOutcome(provider_receipt_fingerprint=b"v" * 32),
            ),
        )
        await repository.transition(
            session,
            actor=handoff_actor,
            request=_transition(
                operation=R7OperationKind.HANDOFF_TRANSITION,
                resource=R7ResourceKind.HANDOFF,
                job_id=job.id,
                resource_id=handoff.id,
                current=R7HandoffState.DISPATCHED,
                target=R7HandoffState.RESULT_RECEIVED,
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        await repository.transition(
            session,
            actor=result_actor,
            request=_transition(
                operation=R7OperationKind.RESULT_TRANSITION,
                resource=R7ResourceKind.EXTERNAL_RESULT,
                job_id=job.id,
                resource_id=result.id,
                current=R7ExternalResultState.RECEIVED,
                target=R7ExternalResultState.QUARANTINED,
                version=1,
                authorization_reference=job.authorization_reference,
                outcome=R7ExternalResultQuarantineOutcome(quarantine_locator_fingerprint=receipt),
            ),
        )
        await repository.transition(
            session,
            actor=result_actor,
            request=_transition(
                operation=R7OperationKind.RESULT_TRANSITION,
                resource=R7ResourceKind.EXTERNAL_RESULT,
                job_id=job.id,
                resource_id=result.id,
                current=R7ExternalResultState.QUARANTINED,
                target=R7ExternalResultState.ACCEPTED_FOR_QA,
                version=2,
                authorization_reference=job.authorization_reference,
            ),
        )
        for version, current, target in (
            (1, R7AttemptState.PREPARED, R7AttemptState.HANDOFF_PENDING),
            (2, R7AttemptState.HANDOFF_PENDING, R7AttemptState.RENDERING),
            (3, R7AttemptState.RENDERING, R7AttemptState.RESULT_RECEIVED),
            (4, R7AttemptState.RESULT_RECEIVED, R7AttemptState.QA_PENDING),
        ):
            await repository.transition(
                session,
                actor=attempt_actor,
                request=_transition(
                    operation=R7OperationKind.ATTEMPT_TRANSITION,
                    resource=R7ResourceKind.ATTEMPT,
                    job_id=job.id,
                    resource_id=attempt.id,
                    current=current,
                    target=target,
                    version=version,
                    authorization_reference=job.authorization_reference,
                ),
            )

        constraints_fingerprint = canonical_sha256(packet_json["output_constraints"])
        technical_checks = [
            {"code": "checksum_matches", "outcome": "pass"},
            {"code": "packet_constraints_match", "outcome": "pass"},
            {"code": "single_frame_supported_raster", "outcome": "pass"},
        ]
        technical_evidence = {
            "byte_size": len(body),
            "checks": technical_checks,
            "height": 80,
            "instruction_checksum": packet.instruction_checksum.hex(),
            "media_type": "image/jpeg",
            "outcome": "pass",
            "output_constraints_fingerprint": constraints_fingerprint.hex(),
            "packet_checksum": packet.packet_checksum.hex(),
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "reference_set_fingerprint": packet.reference_set_fingerprint.hex(),
            "result_checksum": checksum.hex(),
            "ruleset_version": R7_TECHNICAL_QA_RULESET_VERSION,
            "run_number": 1,
            "tool_version": R7_QA_TOOL_VERSION,
            "width": 120,
        }
        technical = R7TechnicalQaResult(
            job_id=job.id,
            external_result_id=result.id,
            generation_packet_id=packet.id,
            result_checksum=checksum,
            packet_checksum=packet.packet_checksum,
            instruction_checksum=packet.instruction_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            output_constraints_fingerprint=constraints_fingerprint,
            byte_size=len(body),
            media_type="image/jpeg",
            width=120,
            height=80,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            run_number=1,
            ruleset_version=R7_TECHNICAL_QA_RULESET_VERSION,
            tool_version=R7_QA_TOOL_VERSION,
            outcome="pass",
            evidence_checksum=canonical_sha256(technical_evidence),
            checks_json=technical_checks,
            created_by_actor_id=actors[R7OperationKind.TECHNICAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        factual_findings = [
            {
                "code": "identity_consistent",
                "detail": "synthetic R7C fixture",
                "outcome": "pass",
            },
            {"code": "geometry_consistent", "outcome": "pass"},
            {"code": "colour_consistent", "outcome": "pass"},
            {"code": "markings_consistent", "outcome": "pass"},
        ]
        factual_evidence = {
            "evidence_mode": "deterministic_test_stub",
            "findings": factual_findings,
            "instruction_checksum": packet.instruction_checksum.hex(),
            "model_version": R7_TEST_STUB_MODEL_VERSION,
            "operator_evidence_reference": None,
            "outcome": "pass",
            "packet_checksum": packet.packet_checksum.hex(),
            "policy_version": R7_RIGHTS_POLICY_VERSION,
            "reference_set_fingerprint": packet.reference_set_fingerprint.hex(),
            "result_checksum": checksum.hex(),
            "ruleset_version": R7_FACTUAL_QA_RULESET_VERSION,
            "run_number": 1,
            "subject_fingerprint": subject.identity_fingerprint.hex(),
            "tool_version": R7_QA_TOOL_VERSION,
        }
        factual = R7FactualVisualQaResult(
            job_id=job.id,
            subject_identity_version_id=subject.id,
            generation_packet_id=packet.id,
            external_result_id=result.id,
            subject_fingerprint=subject.identity_fingerprint,
            packet_checksum=packet.packet_checksum,
            instruction_checksum=packet.instruction_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            result_checksum=checksum,
            ruleset_version=R7_FACTUAL_QA_RULESET_VERSION,
            model_version=R7_TEST_STUB_MODEL_VERSION,
            tool_version=R7_QA_TOOL_VERSION,
            policy_version=R7_RIGHTS_POLICY_VERSION,
            evidence_mode="deterministic_test_stub",
            run_number=1,
            outcome="pass",
            evidence_checksum=canonical_sha256(factual_evidence),
            findings_json=factual_findings,
            created_by_actor_id=actors[R7OperationKind.FACTUAL_QA_RECORD].id,
            audit_correlation_id=uuid4(),
        )
        session.add_all([technical, factual])
        await session.flush([technical, factual])

        await repository.transition(
            session,
            actor=attempt_actor,
            request=_transition(
                operation=R7OperationKind.ATTEMPT_TRANSITION,
                resource=R7ResourceKind.ATTEMPT,
                job_id=job.id,
                resource_id=attempt.id,
                current=R7AttemptState.QA_PENDING,
                target=R7AttemptState.COMPLETED,
                version=5,
                authorization_reference=job.authorization_reference,
            ),
        )

        if rights_disposition != "allowed":
            successor_decided_at = datetime.now(UTC)
            successor_fingerprint = canonical_r7e_disposition_fingerprint(
                source_reference_id=source.id,
                source_reference_checksum=source.reference_record_checksum,
                version=2,
                disposition=rights_disposition,
                restrictions=(),
                licence_policy_identifier="public-domain",
                attribution_required=False,
                attribution_text=None,
                transformation_use="generation_and_transformation",
                decision_authority="owner",
                decision_capability=R7_OWNER_POLICY_CAPABILITY,
                decision_reference="synthetic-owner-supersession",
                decided_at=successor_decided_at,
                policy_version=R7_RIGHTS_POLICY_VERSION,
            )
            session.add(
                R7RightsDisposition(
                    source_reference_version_id=source.id,
                    version_number=2,
                    supersedes_id=rights.id,
                    disposition=rights_disposition,
                    restrictions_json=[],
                    source_reference_checksum=source.reference_record_checksum,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    licence_policy_identifier="public-domain",
                    attribution_required=False,
                    transformation_use="generation_and_transformation",
                    decision_capability=R7_OWNER_POLICY_CAPABILITY,
                    decision_authority="owner",
                    decision_authority_user_id=owner_id,
                    decision_reference="synthetic-owner-supersession",
                    decided_at=successor_decided_at,
                    disposition_fingerprint=successor_fingerprint,
                    created_by_actor_id=actors[R7OperationKind.RIGHTS_DISPOSITION_RECORD].id,
                    audit_correlation_id=uuid4(),
                )
            )

        if technical_outcome != "pass":
            successor_checks = [{"code": "packet_constraints_match", "outcome": technical_outcome}]
            successor_technical_evidence = {
                **technical_evidence,
                "checks": successor_checks,
                "outcome": technical_outcome,
                "run_number": 2,
            }
            session.add(
                R7TechnicalQaResult(
                    job_id=job.id,
                    external_result_id=result.id,
                    generation_packet_id=packet.id,
                    supersedes_id=technical.id,
                    result_checksum=checksum,
                    packet_checksum=packet.packet_checksum,
                    instruction_checksum=packet.instruction_checksum,
                    reference_set_fingerprint=packet.reference_set_fingerprint,
                    output_constraints_fingerprint=constraints_fingerprint,
                    byte_size=len(body),
                    media_type="image/jpeg",
                    width=120,
                    height=80,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    run_number=2,
                    ruleset_version=R7_TECHNICAL_QA_RULESET_VERSION,
                    tool_version=R7_QA_TOOL_VERSION,
                    outcome=technical_outcome,
                    evidence_checksum=canonical_sha256(successor_technical_evidence),
                    checks_json=successor_checks,
                    created_by_actor_id=actors[R7OperationKind.TECHNICAL_QA_RECORD].id,
                    audit_correlation_id=uuid4(),
                )
            )

        if factual_outcome != "pass":
            successor_findings = [
                {"code": "identity_consistent", "outcome": "pass"},
                {"code": "geometry_consistent", "outcome": "pass"},
                {"code": "colour_consistent", "outcome": "pass"},
                {"code": "markings_consistent", "outcome": "pass"},
                {"code": "visual_ambiguity", "outcome": factual_outcome},
            ]
            successor_factual_evidence = {
                **factual_evidence,
                "findings": successor_findings,
                "outcome": factual_outcome,
                "run_number": 2,
            }
            session.add(
                R7FactualVisualQaResult(
                    job_id=job.id,
                    subject_identity_version_id=subject.id,
                    generation_packet_id=packet.id,
                    external_result_id=result.id,
                    supersedes_id=factual.id,
                    subject_fingerprint=subject.identity_fingerprint,
                    packet_checksum=packet.packet_checksum,
                    instruction_checksum=packet.instruction_checksum,
                    reference_set_fingerprint=packet.reference_set_fingerprint,
                    result_checksum=checksum,
                    ruleset_version=R7_FACTUAL_QA_RULESET_VERSION,
                    model_version=R7_TEST_STUB_MODEL_VERSION,
                    tool_version=R7_QA_TOOL_VERSION,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    evidence_mode="deterministic_test_stub",
                    run_number=2,
                    outcome=factual_outcome,
                    evidence_checksum=canonical_sha256(successor_factual_evidence),
                    findings_json=successor_findings,
                    created_by_actor_id=actors[R7OperationKind.FACTUAL_QA_RECORD].id,
                    audit_correlation_id=uuid4(),
                )
            )
        await session.flush()

        rights_fingerprint = api.r7_rights_set_fingerprint(
            [
                (
                    ordinal,
                    source.id,
                    source.reference_record_checksum,
                    rights.id,
                    rights.disposition_fingerprint,
                )
                for ordinal, source, rights in reference_rows
            ]
        )
        qa_fingerprint = api.r7_qa_set_fingerprint(
            technical_qa_result_id=technical.id,
            technical_outcome=technical.outcome,
            technical_evidence_checksum=technical.evidence_checksum,
            factual_visual_qa_result_id=factual.id,
            factual_outcome=factual.outcome,
            factual_evidence_checksum=factual.evidence_checksum,
        )
        command = api.R7CandidateRegistrationCommand(
            idempotency_key=uuid4(),
            operation_version=api.R7C_REGISTRATION_VERSION,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            generation_packet_id=packet.id,
            render_attempt_id=attempt.id,
            external_result_id=result.id,
            catalogue_item_id=item_id,
            expected_item_facts_fingerprint=facts,
            output_checksum=checksum,
            output_byte_size=len(body),
            output_media_type="image/jpeg",
            rights_set_fingerprint=rights_fingerprint,
            technical_qa_result_id=technical.id,
            factual_visual_qa_result_id=factual.id,
            qa_set_fingerprint=qa_fingerprint,
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            temporary_object_receipt_token=receipt_token,
        )
        temp_key = api.r7_temporary_result_key(job.id, result.id)
    await storage.put(key=temp_key, body=body, content_type="image/jpeg")
    return SimpleNamespace(
        owner_id=owner_id,
        item_id=item_id,
        original_item_name=original_item_name,
        job_id=job.id,
        subject_id=subject.id,
        packet_id=packet.id,
        attempt_id=attempt.id,
        result_id=result.id,
        technical_id=technical.id,
        factual_id=factual.id,
        command=command,
        temp_key=temp_key,
        body=body,
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("reference_rights", "expected_credit"),
    [
        ((("cc-by-4.0", "Fixture Author — CC BY 4.0"),), "Fixture Author — CC BY 4.0"),
        (
            (
                ("public-domain", None),
                ("cc0-1.0", None),
                ("cc-by-4.0", "Mixed Fixture Author — CC BY 4.0"),
            ),
            "Mixed Fixture Author — CC BY 4.0",
        ),
        (
            (
                ("cc-by-4.0", "First Fixture Author — CC BY 4.0"),
                ("cc-by-4.0", "First Fixture Author — CC BY 4.0"),
                ("cc-by-4.0", "Second Fixture Author — CC BY 4.0"),
            ),
            "First Fixture Author — CC BY 4.0 · Second Fixture Author — CC BY 4.0",
        ),
    ],
)
async def test_r7e1_registration_preserves_required_public_attribution(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
    reference_rights: tuple[tuple[str, str | None], ...],
    expected_credit: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(
        r7_database,
        r7c_api,
        storage,
        reference_rights=reference_rights,
    )

    registered = await r7c_api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        r7c_settings,
    ).register(graph.command)

    worker = Worker(
        r7_database.sessions,
        r7c_settings,
        NullEmail(),
        storage,
        worker_id=f"r7e1-attribution-{uuid4()}",
    )
    assert await worker.run_once() is True

    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, registered.catalogue_media_id)
        assert media is not None
        assert media.processing_status == "pending_review"
        assert media.attribution_required is True
        assert media.public_attribution == expected_credit


@pytest.mark.integration
@pytest.mark.parametrize("licence", ["public-domain", "cc0-1.0"])
async def test_r7e1_registration_keeps_non_attributed_rights_false_and_null(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
    licence: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(
        r7_database,
        r7c_api,
        storage,
        reference_rights=((licence, None),),
    )

    registered = await r7c_api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        r7c_settings,
    ).register(graph.command)

    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, registered.catalogue_media_id)
        assert media is not None
        assert media.attribution_required is False
        assert media.public_attribution is None


@pytest.mark.integration
@pytest.mark.parametrize(
    "terminal_state",
    [
        R7JobState.CANCEL_REQUESTED,
        R7JobState.CANCELLED,
        R7JobState.COMPLETED,
        R7JobState.FAILED,
    ],
)
async def test_registered_replay_survives_later_terminal_parent_state(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
    terminal_state: R7JobState,
) -> None:
    """Historical registration replay must not depend on the parent's later state."""

    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        r7c_settings,
    )
    first = await service.register(graph.command)

    repository = R7FoundationRepository()
    async with r7_database.sessions.begin() as session:
        owner_actor = await session.scalar(
            select(R7OperationActor).where(
                R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                R7OperationActor.user_id == graph.owner_id,
            )
        )
        service_actor = await session.scalar(
            select(R7OperationActor).where(
                R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                R7OperationActor.non_user_identity == "r7-orchestrator",
            )
        )
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert owner_actor is not None and service_actor is not None and job is not None
        if terminal_state in {R7JobState.CANCEL_REQUESTED, R7JobState.CANCELLED}:
            await repository.transition(
                session,
                actor=owner_actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job.id,
                    resource_id=job.id,
                    current=R7JobState.RUNNING,
                    target=R7JobState.CANCEL_REQUESTED,
                    version=3,
                    authorization_reference=job.authorization_reference,
                ),
            )
            if terminal_state == R7JobState.CANCELLED:
                await repository.transition(
                    session,
                    actor=service_actor,
                    request=_transition(
                        operation=R7OperationKind.JOB_TRANSITION,
                        resource=R7ResourceKind.JOB,
                        job_id=job.id,
                        resource_id=job.id,
                        current=R7JobState.CANCEL_REQUESTED,
                        target=R7JobState.CANCELLED,
                        version=4,
                        authorization_reference=job.authorization_reference,
                    ),
                )
        else:
            await repository.transition(
                session,
                actor=service_actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job.id,
                    resource_id=job.id,
                    current=R7JobState.RUNNING,
                    target=terminal_state,
                    version=3,
                    authorization_reference=job.authorization_reference,
                    failure_code=(
                        "synthetic_terminal_failure"
                        if terminal_state == R7JobState.FAILED
                        else None
                    ),
                ),
            )

    replay = await service.register(graph.command)
    assert replay == first
    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMedia)
                .where(CatalogueMedia.id == first.catalogue_media_id)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.id == first.processing_job_id)
            )
            == 1
        )


@pytest.mark.integration
async def test_r7c_success_replay_converges_without_product_effects(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)

    result = await service.register(graph.command)
    replay = await service.register(graph.command)
    assert replay == result
    assert result.registration_state == "registered"
    assert result.processing_state == "quarantined"
    assert graph.temp_key not in storage.objects

    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, result.catalogue_media_id)
        job = await session.get(BackgroundJob, result.processing_job_id)
        operation = await session.get(R7CandidateRegistrationOperation, result.registration_id)
        actor = (
            await session.get(R7OperationActor, operation.created_by_actor_id)
            if operation is not None
            else None
        )
        assert media is not None and media.processing_status == "quarantined"
        assert media.submitter_user_id is None
        assert job is not None and job.kind == "process_catalogue_media"
        assert operation is not None and operation.catalogue_media_id == media.id
        assert actor is not None
        assert actor.actor_kind == "service"
        assert actor.authority_kind == "bounded_service"
        assert actor.non_user_identity == "r7-orchestrator"
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaDecision)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaItemPublication))
            == 0
        )
        assert (
            await public_rows_from_cohort_publications(
                session, [graph.item_id], derivative_kind="thumbnail"
            )
            == {}
        )


@pytest.mark.integration
async def test_r7c_changed_request_and_concurrent_identical_calls(
    r7_database: Database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    # A successful retry must not hide a deadlock between the two writers.
    database_errors: list[str] = []

    @event.listens_for(r7_database.engine.sync_engine, "handle_error")
    def observe_error(context: ExceptionContext) -> None:
        database_errors.append(str(context.original_exception))

    first, second = await asyncio.gather(
        service.register(graph.command), service.register(graph.command)
    )
    assert first == second
    assert not database_errors
    async with r7_database.sessions() as session:
        stages = await session.scalars(
            select(R7CandidateRegistrationStageEvent.event_type).where(
                R7CandidateRegistrationStageEvent.candidate_registration_id == first.registration_id
            )
        )
        assert sorted(stages) == [
            "copy_verified",
            "media_committed",
            "prepared",
            "registered",
            "source_deleted",
        ]
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="idempotency_conflict"):
        await service.register(replace(graph.command, output_byte_size=len(graph.body) + 1))


@pytest.mark.integration
async def test_r7c_distinct_stages_cannot_share_a_primary_key(
    r7_database: Database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    stable_uuid: Callable[[str], UUID] = r7c_api._stable_uuid
    stage_id = uuid4()

    def collide_stage_ids(label: str) -> UUID:
        return stage_id if label.startswith("stage:") else stable_uuid(label)

    monkeypatch.setattr(r7c_api, "_stable_uuid", collide_stage_ids)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="registration_stage_conflict"):
        await service.register(graph.command)
    async with r7_database.sessions() as session:
        stage = await session.get(R7CandidateRegistrationStageEvent, stage_id)
        assert stage is not None and stage.event_type == "prepared"
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0


@pytest.mark.integration
@pytest.mark.parametrize(
    ("field", "expected_code"),
    [
        ("catalogue_item_id", "registration_scope_denied"),
        ("subject_identity_version_id", "registration_scope_denied"),
        ("generation_packet_id", "registration_scope_denied"),
        ("render_attempt_id", "registration_scope_denied"),
        ("external_result_id", "registration_scope_denied"),
        ("technical_qa_result_id", "registration_scope_denied"),
        ("factual_visual_qa_result_id", "registration_scope_denied"),
    ],
)
async def test_r7c_cross_lineage_substitution_is_non_disclosing(
    r7_database,  # type: ignore[no-untyped-def]
    r7c_api: ModuleType,
    r7c_settings: Settings,
    field: str,
    expected_code: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match=expected_code):
        await service.register(replace(graph.command, **{field: uuid4()}))


@pytest.mark.integration
@pytest.mark.parametrize(
    "disposition",
    ["unknown", "unverified", "restricted", "forbidden", "legal_review_required"],
)
async def test_r7c_every_non_allowed_rights_state_fails_closed(
    r7_database,  # type: ignore[no-untyped-def]
    r7c_api: ModuleType,
    r7c_settings: Settings,
    disposition: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage, rights_disposition=disposition)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="rights_not_eligible"):
        await service.register(graph.command)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("technical", "factual"),
    [("fail", "pass"), ("needs_review", "pass"), ("pass", "fail"), ("pass", "needs_review")],
)
async def test_r7c_incomplete_or_failed_qa_fails_closed(
    r7_database,  # type: ignore[no-untyped-def]
    r7c_api: ModuleType,
    r7c_settings: Settings,
    technical: str,
    factual: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(
        r7_database,
        r7c_api,
        storage,
        technical_outcome=technical,
        factual_outcome=factual,
    )
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="qa_not_eligible"):
        await service.register(graph.command)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("mutation", "expected_code"),
    [
        ("bytes", "output_checksum_mismatch"),
        ("size", "output_size_mismatch"),
        ("type", "output_media_type_mismatch"),
        ("receipt", "temporary_object_receipt_invalid"),
    ],
)
async def test_r7c_bytes_size_type_and_receipt_are_exact(
    r7_database,  # type: ignore[no-untyped-def]
    r7c_api: ModuleType,
    r7c_settings: Settings,
    mutation: str,
    expected_code: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    command = graph.command
    if mutation == "bytes":
        storage.objects[graph.temp_key] = _jpeg("navy")
    elif mutation == "size":
        command = replace(command, output_byte_size=len(graph.body) + 1)
    elif mutation == "type":
        command = replace(command, output_media_type="image/png")
    else:
        command = replace(command, temporary_object_receipt_token="foreign-token")
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match=expected_code):
        await service.register(command)


@pytest.mark.integration
async def test_r7c_stale_item_and_revoked_owner_do_not_create_intent(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, graph.item_id)
        assert item is not None
        item.name = "Changed after authorization"
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="item_facts_stale"):
        await service.register(graph.command)
    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, graph.item_id)
        owner = await session.get(User, graph.owner_id)
        assert item is not None and owner is not None
        item.name = graph.original_item_name
        owner.is_owner_admin = False
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="registration_scope_denied"):
        await service.register(graph.command)


@pytest.mark.integration
async def test_r7c_fresh_authorization_is_rechecked_at_atomic_media_commit(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    changed = False

    async def invalidate(name: str) -> None:
        nonlocal changed
        if name != "before_media_commit" or changed:
            return
        changed = True
        async with r7_database.sessions.begin() as session:
            item = await session.get(CatalogueItem, graph.item_id)
            assert item is not None
            item.name = "Changed between copy and atomic commit"

    service = r7c_api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        r7c_settings,
        checkpoint=invalidate,
    )
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="item_facts_stale"):
        await service.register(graph.command)

    async with r7_database.sessions() as session:
        operation = await session.scalar(
            select(R7CandidateRegistrationOperation).where(
                R7CandidateRegistrationOperation.idempotency_key == graph.command.idempotency_key
            )
        )
        assert operation is not None and operation.state == "failed"
        assert operation.catalogue_media_id is None
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0
        quarantine_key = operation.intended_quarantine_storage_key
        assert quarantine_key is not None
    assert graph.temp_key not in storage.objects
    assert quarantine_key not in storage.objects


@pytest.mark.integration
async def test_r7e1_superseded_attribution_is_rejected_at_locked_commit(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(
        r7_database,
        r7c_api,
        storage,
        reference_rights=(("cc-by-4.0", "Original Fixture Author — CC BY 4.0"),),
    )
    changed = False

    async def supersede_rights(name: str) -> None:
        nonlocal changed
        if name != "before_media_commit" or changed:
            return
        changed = True
        async with r7_database.sessions.begin() as session:
            membership = await session.scalar(
                select(R7GenerationPacketReference).where(
                    R7GenerationPacketReference.packet_id == graph.packet_id
                )
            )
            assert membership is not None
            source = await session.get(
                R7SourceReferenceVersion, membership.source_reference_version_id
            )
            rights = await session.get(R7RightsDisposition, membership.rights_disposition_id)
            assert source is not None and rights is not None
            decided_at = datetime.now(UTC)
            replacement_credit = "Replacement Fixture Author — CC BY 4.0"
            session.add(
                R7RightsDisposition(
                    source_reference_version_id=source.id,
                    version_number=2,
                    supersedes_id=rights.id,
                    disposition="allowed",
                    restrictions_json=[],
                    source_reference_checksum=source.reference_record_checksum,
                    policy_version=R7_RIGHTS_POLICY_VERSION,
                    licence_policy_identifier="cc-by-4.0",
                    attribution_required=True,
                    attribution_text=replacement_credit,
                    transformation_use="generation_and_transformation",
                    decision_capability=R7_OWNER_POLICY_CAPABILITY,
                    decision_authority="owner",
                    decision_authority_user_id=graph.owner_id,
                    decision_reference="synthetic-owner-replacement",
                    decided_at=decided_at,
                    disposition_fingerprint=canonical_r7e_disposition_fingerprint(
                        source_reference_id=source.id,
                        source_reference_checksum=source.reference_record_checksum,
                        version=2,
                        disposition="allowed",
                        restrictions=(),
                        licence_policy_identifier="cc-by-4.0",
                        attribution_required=True,
                        attribution_text=replacement_credit,
                        transformation_use="generation_and_transformation",
                        decision_authority="owner",
                        decision_capability=R7_OWNER_POLICY_CAPABILITY,
                        decision_reference="synthetic-owner-replacement",
                        decided_at=decided_at,
                        policy_version=R7_RIGHTS_POLICY_VERSION,
                    ),
                    created_by_actor_id=rights.created_by_actor_id,
                    audit_correlation_id=uuid4(),
                )
            )

    service = r7c_api.R7CandidateRegistrationService(
        r7_database.sessions,
        storage,
        r7c_settings,
        checkpoint=supersede_rights,
    )
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="rights_not_eligible"):
        await service.register(graph.command)

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0


@pytest.mark.integration
@pytest.mark.parametrize(
    "checkpoint",
    [
        "before_durable_intent",
        "after_durable_intent",
        "before_storage_copy",
        "after_storage_copy",
        "before_media_commit",
        "after_media_commit_before_registered",
        "after_registered_before_cleanup",
    ],
)
async def test_r7c_restart_resumes_every_prepare_commit_boundary(
    r7_database,  # type: ignore[no-untyped-def]
    r7c_api: ModuleType,
    r7c_settings: Settings,
    checkpoint: str,
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    failed = False

    async def inject(name: str) -> None:
        nonlocal failed
        if name == checkpoint and not failed:
            failed = True
            raise RuntimeError(f"injected:{name}")

    interrupted = r7c_api.R7CandidateRegistrationService(
        r7_database.sessions, storage, r7c_settings, checkpoint=inject
    )
    with pytest.raises(RuntimeError, match=f"injected:{checkpoint}"):
        await interrupted.register(graph.command)

    resumed = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    result = await resumed.register(graph.command)
    assert result.registration_state == "registered"
    assert graph.temp_key not in storage.objects
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1


@pytest.mark.integration
async def test_r7c_duplicate_output_is_explicit_and_does_not_multiply_media(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    first = await service.register(graph.command)
    duplicate = replace(graph.command, idempotency_key=uuid4())
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="output_already_registered"):
        await service.register(duplicate)
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1
        assert await session.get(CatalogueMedia, first.catalogue_media_id) is not None


@pytest.mark.integration
async def test_r7c_existing_manual_checksum_is_not_registered_again(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    manual_id = uuid4()
    now = datetime.now(UTC)
    async with r7_database.sessions.begin() as session:
        session.add(
            CatalogueMedia(
                id=manual_id,
                catalogue_item_id=graph.item_id,
                original_target_catalogue_item_id=graph.item_id,
                submitter_user_id=graph.owner_id,
                quarantine_storage_key=f"catalogue-media/quarantine/{graph.owner_id}/{manual_id}",
                original_storage_key=f"catalogue-media/originals/{manual_id}/original",
                original_filename="manual-existing.jpg",
                declared_media_type="image/jpeg",
                detected_media_type="image/jpeg",
                byte_size=len(graph.body),
                width=64,
                height=48,
                content_sha256=graph.command.output_checksum,
                processing_status="pending_review",
                content_kind="prototype_illustration",
                prototype_granularity="exact_modification",
                rights_basis="generated",
                rights_declaration_version="catalogue-media-rights-v1",
                rights_declared_at=now,
                rights_confirmed=True,
                evidence_note="Synthetic existing manual candidate",
                attribution_required=False,
                sort_order=0,
                is_primary=False,
                upload_expires_at=now + timedelta(hours=1),
                review_fingerprint=hashlib.sha256(b"manual-existing").digest(),
            )
        )
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="output_already_registered"):
        await service.register(graph.command)
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(R7CandidateRegistrationOperation))
            == 0
        )


@pytest.mark.integration
async def test_r7c_request_has_no_caller_supplied_authority_or_storage_key(
    r7c_api: ModuleType,
) -> None:
    fields = set(r7c_api.R7CandidateRegistrationCommand.__dataclass_fields__)
    assert fields.isdisjoint(
        {
            "actor_id",
            "actor_kind",
            "authority_kind",
            "authorization_reference",
            "bucket",
            "service_identity",
            "storage_key",
            "temporary_storage_key",
        }
    )


@pytest.mark.integration
async def test_r7c_exact_cleanup_failure_is_durable_and_replay_recovers(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = FailTemporaryDeleteOnceStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="temporary_cleanup_required"):
        await service.register(graph.command)
    assert graph.temp_key in storage.objects
    recovered = await service.register(graph.command)
    assert recovered.registration_state == "registered"
    assert graph.temp_key not in storage.objects
    async with r7_database.sessions() as session:
        events = list(
            await session.scalars(
                select(R7CandidateRegistrationStageEvent).order_by(
                    R7CandidateRegistrationStageEvent.created_at,
                    R7CandidateRegistrationStageEvent.id,
                )
            )
        )
        assert {event.event_type for event in events} >= {
            "cleanup_required",
            "source_deleted",
        }
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1


@pytest.mark.integration
async def test_r7c_private_packet_marker_fails_before_intent(
    r7_database,
    r7c_api: ModuleType,
    r7c_settings: Settings,  # type: ignore[no-untyped-def]
) -> None:
    storage = MemoryStorage()
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    async with r7_database.engine.begin() as connection:
        await connection.execute(text("ALTER TABLE r7_generation_packets DISABLE TRIGGER USER"))
        try:
            await connection.execute(
                text(
                    "UPDATE r7_generation_packets "
                    "SET packet_json = jsonb_build_object('private_media', 'forbidden') "
                    "WHERE id = :packet_id"
                ),
                {"packet_id": graph.packet_id},
            )
        finally:
            await connection.execute(text("ALTER TABLE r7_generation_packets ENABLE TRIGGER USER"))
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, r7c_settings)
    with pytest.raises(r7c_api.R7CandidateRegistrationError, match="packet_not_eligible"):
        await service.register(graph.command)
    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count()).select_from(R7CandidateRegistrationStageEvent)
            )
            == 0
        )


@pytest.mark.integration
async def test_r7c_real_garage_and_normal_worker_convergence(
    r7_database,
    r7c_api: ModuleType,  # type: ignore[no-untyped-def]
) -> None:
    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure the isolated Garage service for R7C storage proof")
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7c-real-worker",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=SecretStr(access_key),
        s3_secret_key=SecretStr(secret_key),
        s3_manage_bucket=True,
    )
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin="http://testserver")
    graph = await _r7c_graph(r7_database, r7c_api, storage)
    service = r7c_api.R7CandidateRegistrationService(r7_database.sessions, storage, settings)
    result = await service.register(graph.command)
    async with r7_database.sessions() as session:
        operation = await session.get(R7CandidateRegistrationOperation, result.registration_id)
        assert operation is not None
        quarantine = operation.intended_quarantine_storage_key
        assert quarantine is not None
    _unused_quarantine, original, derivatives = catalogue_media_keys(
        result.catalogue_media_id, operation.created_by_actor_id
    )
    exact_keys = [graph.temp_key, quarantine, original, *derivatives.values()]
    try:
        worker = Worker(
            r7_database.sessions,
            settings,
            NullEmail(),  # type: ignore[arg-type]
            storage,
            worker_id="r7c-real-worker:one",
        )
        assert await worker.run_once() is True
        async with r7_database.sessions() as session:
            media = await session.get(CatalogueMedia, result.catalogue_media_id)
            job = await session.get(BackgroundJob, result.processing_job_id)
            derivative_rows = list(
                await session.scalars(
                    select(CatalogueMediaDerivative).where(
                        CatalogueMediaDerivative.catalogue_media_id == result.catalogue_media_id
                    )
                )
            )
            assert media is not None and media.processing_status == "pending_review"
            assert job is not None and job.status == "succeeded"
            assert {row.kind for row in derivative_rows} == {
                "thumbnail",
                "gallery",
                "detail",
            }
            assert (
                await public_rows_from_cohort_publications(
                    session, [graph.item_id], derivative_kind="thumbnail"
                )
                == {}
            )
        with pytest.raises(StorageNotFound):
            await storage.head(key=graph.temp_key)
        with pytest.raises(StorageNotFound):
            await storage.head(key=quarantine)
        assert (await storage.head(key=original)).byte_size == len(graph.body)
        for key in derivatives.values():
            assert (await storage.head(key=key)).byte_size > 0
    finally:
        for key in exact_keys:
            await storage.delete(key=key)
        for key in exact_keys:
            with pytest.raises(StorageNotFound):
                await storage.head(key=key)
