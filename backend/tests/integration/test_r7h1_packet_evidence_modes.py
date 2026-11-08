"""RED-first contract for versioned R7 packet evidence modes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from tests.integration.test_r7h_pilot import _seal_text_only, _text_only_packet

from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueItem
from scale_model_collection.r7_handoff import (
    R7D_INTERACTIVE_PROVIDER,
    R7D_STUB_PROVIDER,
    R7HandoffError,
    R7ProviderExportInput,
    build_provider_bundle,
)
from scale_model_collection.r7_media_recovery import (
    R7Conflict,
    R7PacketEvidenceMode,
    canonical_packet_evidence_fingerprint,
)
from scale_model_collection.r7_models import (
    R7GenerationPacket,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_rights_qa import validate_r7_packet_eligibility

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

TEXT_ONLY_MODE = "research_grounded_text_only"
TEXT_ONLY_MODE_VERSION = 1


def _expected_text_only_fingerprint(dossier_fingerprint: bytes) -> bytes:
    digest = hashlib.sha256()
    digest.update(b"r7-packet-evidence\x00research_grounded_text_only\x00")
    digest.update(TEXT_ONLY_MODE_VERSION.to_bytes(4, "big", signed=True))
    digest.update(dossier_fingerprint)
    return digest.digest()


async def test_r7h1_text_only_packet_seals_without_reference_membership(
    r7_database: Database,
) -> None:
    """The historical P2 requirement is a normal success expectation, not an xfail."""

    graph = await _text_only_packet(r7_database)
    await _seal_text_only(r7_database, graph)

    async with r7_database.sessions() as session:
        packet = await session.get(R7GenerationPacket, graph.packet_id)
        assert packet is not None
        assert packet.assembly_state == "sealed"
        assert packet.reference_set_fingerprint is not None


async def test_r7h1_text_only_python_postgresql_fingerprint_parity(
    r7_database: Database,
) -> None:
    """PostgreSQL must independently reproduce the versioned text-only fingerprint."""

    graph = await _text_only_packet(r7_database)
    expected = _expected_text_only_fingerprint(graph.dossier_fingerprint)
    async with r7_database.sessions() as session:
        actual = await session.scalar(
            text("SELECT r7_packet_evidence_fingerprint(:packet_id)"),
            {"packet_id": graph.packet_id},
        )
    assert actual == expected


async def test_r7h1_postgresql_accepts_valid_text_only_seal_and_eligibility(
    r7_database: Database,
) -> None:
    """The database accepts only the complete explicit zero-reference text-only shape."""

    graph = await _text_only_packet(r7_database)
    expected = canonical_packet_evidence_fingerprint(
        evidence_mode=TEXT_ONLY_MODE,
        evidence_mode_version=TEXT_ONLY_MODE_VERSION,
        platform_reference_pixels_supplied=False,
        owner_external_reference_use_declared=False,
        factual_dossier_fingerprint=graph.dossier_fingerprint,
        owner_reference_attestation_fingerprint=None,
        membership_rows=[],
    )
    async with r7_database.sessions.begin() as session:
        await session.execute(
            text(
                "UPDATE r7_generation_packets SET "
                "evidence_mode = :mode, evidence_mode_version = :mode_version, "
                "platform_reference_pixels_supplied = false, "
                "owner_external_reference_use_declared = false, "
                "factual_dossier_schema_version = 1, "
                "factual_dossier_fingerprint = :dossier_fingerprint, "
                "factual_dossier_json = CAST(:dossier_json AS jsonb), "
                "reference_set_fingerprint = :fingerprint, assembly_state = 'sealed', "
                "sealed_at = clock_timestamp(), sealed_by_actor_id = :actor_id, "
                "seal_audit_correlation_id = :audit_id "
                "WHERE id = :packet_id"
            ),
            {
                "actor_id": graph.packet_actor_id,
                "audit_id": uuid4(),
                "dossier_fingerprint": graph.dossier_fingerprint,
                "dossier_json": json.dumps(graph.dossier_json),
                "fingerprint": expected,
                "mode": TEXT_ONLY_MODE,
                "mode_version": TEXT_ONLY_MODE_VERSION,
                "packet_id": graph.packet_id,
            },
        )
        eligible = await session.scalar(
            text("SELECT r7e_packet_is_eligible(:packet_id)"),
            {"packet_id": graph.packet_id},
        )
    assert eligible is True


async def test_r7h1_text_only_service_eligibility_and_handoff_are_reference_free(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(r7_database)
    await _seal_text_only(r7_database, graph)
    async with r7_database.sessions() as session:
        eligibility = await validate_r7_packet_eligibility(
            session, job_id=graph.job_id, packet_id=graph.packet_id
        )
        packet = eligibility.packet
        subject = eligibility.subject

    assert eligibility.reference_rows == ()
    assert eligibility.public_attribution.attribution_required is False
    assert eligibility.public_attribution.public_attribution is None
    bundle = build_provider_bundle(_provider_input(packet, subject, provider=R7D_STUB_PROVIDER))
    document = json.loads(bundle.body)
    assert document["evidence_mode"] == TEXT_ONLY_MODE
    assert document["factual_dossier_fingerprint"] == graph.dossier_fingerprint.hex()
    assert not _contains_forbidden_provider_material(document)


async def test_r7h1_owner_guided_seals_and_requires_interactive_handoff(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(
        r7_database,
        evidence_mode=R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION,
    )
    await _seal_text_only(r7_database, graph)
    async with r7_database.sessions() as session:
        eligibility = await validate_r7_packet_eligibility(
            session, job_id=graph.job_id, packet_id=graph.packet_id
        )
        packet = eligibility.packet
        subject = eligibility.subject

    assert eligibility.reference_rows == ()
    assert eligibility.public_attribution.attribution_required is False
    with pytest.raises(R7HandoffError, match="owner_guided_interactive_required"):
        build_provider_bundle(_provider_input(packet, subject, provider=R7D_STUB_PROVIDER))

    bundle = build_provider_bundle(
        _provider_input(packet, subject, provider=R7D_INTERACTIVE_PROVIDER)
    )
    document = json.loads(bundle.body)
    assert document["evidence_mode"] == "owner_guided_visual_reconstruction"
    assert document["owner_reference_attestation"]["reference_count"] == 2
    assert "owner_user_id" not in document["owner_reference_attestation"]
    assert not _contains_forbidden_provider_material(document)

    async with r7_database.sessions() as session:
        sql_fingerprint = await session.scalar(
            text("SELECT r7_packet_evidence_fingerprint(:packet_id)"),
            {"packet_id": graph.packet_id},
        )
    assert sql_fingerprint == packet.reference_set_fingerprint


async def test_r7h1_seal_replay_is_exact_and_evidence_fields_are_immutable(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(r7_database)
    audit_id = uuid4()
    await _seal_text_only(r7_database, graph, audit_correlation_id=audit_id)
    await _seal_text_only(r7_database, graph, audit_correlation_id=audit_id)
    with pytest.raises(R7Conflict, match="packet_seal_conflict"):
        await _seal_text_only(r7_database, graph, audit_correlation_id=uuid4())

    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="immutable packet"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets "
                        "SET evidence_mode = 'owner_guided_visual_reconstruction' "
                        "WHERE id = :packet_id"
                    ),
                    {"packet_id": graph.packet_id},
                )


async def test_r7h1_nonvisual_bundle_rejects_reference_url_material(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(r7_database)
    await _seal_text_only(r7_database, graph)
    async with r7_database.sessions() as session:
        packet = await session.get(R7GenerationPacket, graph.packet_id)
        subject = await session.get(R7SubjectIdentityVersion, graph.subject_id)
        assert packet is not None and subject is not None
    value = _provider_input(packet, subject, provider=R7D_STUB_PROVIDER)
    instructions = dict(value.rendering_instructions)
    instructions["instruction"] = "Use https://forbidden.example/reference.jpg"
    with pytest.raises(R7HandoffError, match="provider_bundle_reference_material_denied"):
        build_provider_bundle(replace(value, rendering_instructions=instructions))


async def test_r7h1_python_postgresql_item_fingerprint_parity_and_stale_facts(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(r7_database)
    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, graph.item_id)
        assert item is not None
        item.name = 'R7H.1 "Москвич" 🚗\nmodel'
        await session.flush([item])
        python_fingerprint = item_facts_fingerprint(item)
        postgres_fingerprint = await session.scalar(
            text("SELECT r7_catalogue_item_facts_fingerprint(:item_id)"),
            {"item_id": graph.item_id},
        )
    assert postgres_fingerprint == python_fingerprint

    with pytest.raises(R7Conflict, match="packet_item_facts_stale"):
        await _seal_text_only(r7_database, graph)
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="current item facts are invalid"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets SET assembly_state = 'sealed', "
                        "reference_set_fingerprint = r7_packet_evidence_fingerprint(id), "
                        "sealed_at = clock_timestamp(), sealed_by_actor_id = :actor_id, "
                        "seal_audit_correlation_id = :audit_id WHERE id = :packet_id"
                    ),
                    {
                        "actor_id": graph.packet_actor_id,
                        "audit_id": uuid4(),
                        "packet_id": graph.packet_id,
                    },
                )


async def test_r7h1_superseded_subject_rejects_python_and_postgresql_seal(
    r7_database: Database,
) -> None:
    graph = await _text_only_packet(r7_database)
    async with r7_database.sessions.begin() as session:
        subject = await session.get(R7SubjectIdentityVersion, graph.subject_id)
        assert subject is not None
        session.add(
            R7SubjectIdentityVersion(
                job_id=subject.job_id,
                catalogue_item_id=subject.catalogue_item_id,
                version_number=2,
                supersedes_id=subject.id,
                normalized_identity=subject.normalized_identity,
                granularity=subject.granularity,
                facts_fingerprint=subject.facts_fingerprint,
                identity_fingerprint=hashlib.sha256(b"superseding identity").digest(),
                identity_json=dict(subject.identity_json),
                created_by_actor_id=subject.created_by_actor_id,
                audit_correlation_id=uuid4(),
            )
        )

    with pytest.raises(R7Conflict, match="packet_subject_not_current"):
        await _seal_text_only(r7_database, graph)
    async with r7_database.sessions.begin() as session:
        with pytest.raises(DBAPIError, match="packet evidence shape is invalid"):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets SET assembly_state = 'sealed', "
                        "reference_set_fingerprint = r7_packet_evidence_fingerprint(id), "
                        "sealed_at = clock_timestamp(), sealed_by_actor_id = :actor_id, "
                        "seal_audit_correlation_id = :audit_id WHERE id = :packet_id"
                    ),
                    {
                        "actor_id": graph.packet_actor_id,
                        "audit_id": uuid4(),
                        "packet_id": graph.packet_id,
                    },
                )


def _provider_input(
    packet: R7GenerationPacket,
    subject: R7SubjectIdentityVersion,
    *,
    provider: str,
) -> R7ProviderExportInput:
    return R7ProviderExportInput(
        handoff_id=uuid4(),
        attempt_id=uuid4(),
        request_idempotency_key=uuid4(),
        subject_facts=subject.identity_json,
        content_kind=packet.packet_json["content_kind"],
        prototype_granularity=packet.packet_json["prototype_granularity"],
        rendering_instructions=packet.packet_json["rendering_instructions"],  # type: ignore[arg-type]
        packet_checksum=packet.packet_checksum,
        reference_set_fingerprint=packet.reference_set_fingerprint,
        instruction_checksum=packet.instruction_checksum,
        provider=provider,
        model="r7h1-synthetic-model",
        model_version="r7h1-v1",
        output_constraints=packet.packet_json["output_constraints"],  # type: ignore[arg-type]
        deadline_at=datetime.now(UTC) + timedelta(minutes=10),
        evidence_mode=packet.evidence_mode,
        evidence_mode_version=packet.evidence_mode_version,
        factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
        owner_reference_attestation_fingerprint=(packet.owner_reference_attestation_fingerprint),
        owner_reference_attestation=packet.owner_reference_attestation_json,
    )


def _contains_forbidden_provider_material(value: object) -> bool:
    serialized = json.dumps(value, sort_keys=True).casefold()
    return any(
        marker in serialized
        for marker in (
            "http://",
            "https://",
            "private_media",
            "reference_bytes",
            "retained_asset",
            "source_url",
            "storage_key",
        )
    )


@pytest.mark.parametrize(
    ("mode", "version", "platform_pixels", "owner_external", "keep_dossier"),
    [
        ("unknown_mode", 1, False, False, True),
        (TEXT_ONLY_MODE, 2, False, False, True),
        (TEXT_ONLY_MODE, 1, True, False, True),
        (TEXT_ONLY_MODE, 1, False, True, True),
        (TEXT_ONLY_MODE, 1, False, False, False),
        ("owner_guided_visual_reconstruction", 1, True, True, True),
        ("owner_guided_visual_reconstruction", 1, False, True, True),
        ("licensed_visual_conditioning", 1, True, False, True),
    ],
)
async def test_r7h1_direct_sql_rejects_invalid_mode_shapes(
    r7_database: Database,
    mode: str,
    version: int,
    platform_pixels: bool,
    owner_external: bool,
    keep_dossier: bool,
) -> None:
    graph = await _text_only_packet(r7_database)
    async with r7_database.sessions.begin() as session:
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "INSERT INTO r7_generation_packets ("
                        "id, job_id, subject_identity_version_id, packet_version, supersedes_id, "
                        "packet_checksum, instruction_checksum, reference_set_fingerprint, "
                        "assembly_state, transformation_description, sanitized_for_provider, "
                        "packet_json, schema_version, created_by_actor_id, audit_correlation_id, "
                        "evidence_mode, evidence_mode_version, "
                        "platform_reference_pixels_supplied, "
                        "owner_external_reference_use_declared, "
                        "factual_dossier_schema_version, factual_dossier_fingerprint, "
                        "factual_dossier_json) "
                        "SELECT :new_id, job_id, subject_identity_version_id, packet_version + 1, "
                        "id, packet_checksum, instruction_checksum, NULL, 'assembling', "
                        "transformation_description, sanitized_for_provider, packet_json, "
                        "schema_version, created_by_actor_id, :audit_id, :mode, :mode_version, "
                        ":platform_pixels, :owner_external, "
                        "CASE WHEN :keep_dossier THEN factual_dossier_schema_version END, "
                        "CASE WHEN :keep_dossier THEN factual_dossier_fingerprint END, "
                        "CASE WHEN :keep_dossier THEN factual_dossier_json END "
                        "FROM r7_generation_packets WHERE id = :packet_id"
                    ),
                    {
                        "audit_id": uuid4(),
                        "keep_dossier": keep_dossier,
                        "mode": mode,
                        "mode_version": version,
                        "new_id": uuid4(),
                        "owner_external": owner_external,
                        "packet_id": graph.packet_id,
                        "platform_pixels": platform_pixels,
                    },
                )
