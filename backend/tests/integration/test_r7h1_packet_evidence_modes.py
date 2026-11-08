"""RED-first contract for versioned R7 packet evidence modes."""

from __future__ import annotations

import hashlib
import json
from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_r7h_pilot import _seal_text_only, _text_only_packet

from scale_model_collection.database import Database
from scale_model_collection.r7_media_recovery import canonical_sha256
from scale_model_collection.r7_models import R7GenerationPacket

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

TEXT_ONLY_MODE = "research_grounded_text_only"
TEXT_ONLY_MODE_VERSION = 1
TEXT_ONLY_DOSSIER = {
    "catalogue_item_facts_fingerprint": "11" * 32,
    "declaration": "no_third_party_reference_pixels_supplied",
    "required_facts": {
        "canonical_name": "R7H.1 synthetic text-only vehicle",
        "colour": "blue",
        "manufacturer": "OMA synthetic fixture",
        "model_number": "R7H1-P2",
        "scale": "1:43",
    },
    "schema_version": 1,
    "subject_identity_fingerprint": "22" * 32,
    "subject_identity_version_id": "00000000-0000-0000-0000-000000000001",
    "target_granularity": "exact_modification",
    "target_view": "front_three_quarter",
}
TEXT_ONLY_DOSSIER_FINGERPRINT = canonical_sha256(TEXT_ONLY_DOSSIER)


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
    expected = _expected_text_only_fingerprint(TEXT_ONLY_DOSSIER_FINGERPRINT)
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
    expected = _expected_text_only_fingerprint(TEXT_ONLY_DOSSIER_FINGERPRINT)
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
                "dossier_fingerprint": TEXT_ONLY_DOSSIER_FINGERPRINT,
                "dossier_json": json.dumps(TEXT_ONLY_DOSSIER),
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
