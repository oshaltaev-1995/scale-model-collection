"""R7H.1 0076 -> 0077 data-bearing migration and fail-closed downgrade."""

from __future__ import annotations

import importlib
import json
from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.integration.test_r7d_handoff import _graph
from tests.integration.test_r7h_pilot import _text_only_packet

from scale_model_collection.database import Database

pytestmark = pytest.mark.integration


async def test_r7h1_upgrade_preserves_existing_visual_packet_and_defaults() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        database = Database(database_url)
        api = importlib.import_module("scale_model_collection.r7_handoff")
        graph = await _graph(database, api)
        assembling_id = uuid4()
        assembling_checksum = b"A" * 32
        assembling_json = {"state": "assembling", "references": []}
        async with database.sessions.begin() as session:
            await session.execute(
                text(
                    "INSERT INTO r7_generation_packets ("
                    "id, job_id, subject_identity_version_id, packet_version, supersedes_id, "
                    "packet_checksum, instruction_checksum, reference_set_fingerprint, "
                    "assembly_state, transformation_description, sanitized_for_provider, "
                    "packet_json, schema_version, created_by_actor_id, audit_correlation_id, "
                    "evidence_mode, evidence_mode_version, "
                    "platform_reference_pixels_supplied, "
                    "owner_external_reference_use_declared) "
                    "SELECT :assembling_id, job_id, subject_identity_version_id, "
                    "packet_version + 1, id, :packet_checksum, instruction_checksum, NULL, "
                    "'assembling', transformation_description, sanitized_for_provider, "
                    "CAST(:packet_json AS jsonb), schema_version, created_by_actor_id, "
                    ":audit_id, 'licensed_visual_conditioning', 1, true, false "
                    "FROM r7_generation_packets WHERE id = :packet_id"
                ),
                {
                    "assembling_id": assembling_id,
                    "audit_id": uuid4(),
                    "packet_checksum": assembling_checksum,
                    "packet_id": graph.packet_id,
                    "packet_json": json.dumps(assembling_json),
                },
            )
            before = (
                await session.execute(
                    text(
                        "SELECT packet_checksum, reference_set_fingerprint, packet_json "
                        "FROM r7_generation_packets WHERE id = :packet_id"
                    ),
                    {"packet_id": graph.packet_id},
                )
            ).one()
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261103_0076")
        assert downgrade.returncode == 0, downgrade.stderr
        upgrade = await _alembic(database_url, "upgrade", "20261108_0077")
        assert upgrade.returncode == 0, upgrade.stderr

        database = Database(database_url)
        async with database.sessions() as session:
            after = (
                await session.execute(
                    text(
                        "SELECT packet_checksum, reference_set_fingerprint, packet_json, "
                        "evidence_mode, evidence_mode_version, "
                        "platform_reference_pixels_supplied, "
                        "owner_external_reference_use_declared "
                        "FROM r7_generation_packets WHERE id = :packet_id"
                    ),
                    {"packet_id": graph.packet_id},
                )
            ).one()
            assembling_after = (
                await session.execute(
                    text(
                        "SELECT packet_checksum, reference_set_fingerprint, packet_json, "
                        "assembly_state, evidence_mode, evidence_mode_version, "
                        "platform_reference_pixels_supplied, "
                        "owner_external_reference_use_declared "
                        "FROM r7_generation_packets WHERE id = :packet_id"
                    ),
                    {"packet_id": assembling_id},
                )
            ).one()
            defaults = (
                await session.execute(
                    text(
                        "SELECT column_name, column_default FROM information_schema.columns "
                        "WHERE table_schema = 'public' "
                        "AND table_name = 'r7_generation_packets' "
                        "AND column_name IN ('evidence_mode', 'evidence_mode_version', "
                        "'platform_reference_pixels_supplied', "
                        "'owner_external_reference_use_declared')"
                    )
                )
            ).all()
        await database.dispose()

        assert tuple(after[:3]) == tuple(before)
        assert after.evidence_mode == "licensed_visual_conditioning"
        assert after.evidence_mode_version == 1
        assert after.platform_reference_pixels_supplied is True
        assert after.owner_external_reference_use_declared is False
        assert assembling_after.packet_checksum == assembling_checksum
        assert assembling_after.reference_set_fingerprint is None
        assert assembling_after.packet_json == assembling_json
        assert assembling_after.assembly_state == "assembling"
        assert assembling_after.evidence_mode == "licensed_visual_conditioning"
        assert assembling_after.evidence_mode_version == 1
        assert assembling_after.platform_reference_pixels_supplied is True
        assert assembling_after.owner_external_reference_use_declared is False
        assert {name: value for name, value in defaults} == {
            "evidence_mode": None,
            "evidence_mode_version": None,
            "owner_external_reference_use_declared": None,
            "platform_reference_pixels_supplied": None,
        }


async def test_r7h1_downgrade_rejects_nonvisual_packet_without_reinterpretation() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        database = Database(database_url)
        graph = await _text_only_packet(database)
        await database.dispose()

        # The fixture uses the current ORM. Commit the historical starting revision
        # separately so a rejected downgrade leaves the database at exactly 0077.
        at_0077 = await _alembic(database_url, "downgrade", "20261108_0077")
        assert at_0077.returncode == 0, at_0077.stderr

        downgrade = await _alembic(database_url, "downgrade", "20261103_0076")
        assert downgrade.returncode != 0
        assert "nonvisual packet evidence cannot be reinterpreted" in downgrade.stderr
        current = await _alembic(database_url, "current")
        assert current.returncode == 0
        assert current.stdout.strip() == "20261108_0077"

        database = Database(database_url)
        async with database.sessions() as session:
            row = (
                await session.execute(
                    text(
                        "SELECT evidence_mode, factual_dossier_fingerprint "
                        "FROM r7_generation_packets WHERE id = :packet_id"
                    ),
                    {"packet_id": graph.packet_id},
                )
            ).one()
        await database.dispose()
        assert row.evidence_mode == "research_grounded_text_only"
        assert row.factual_dossier_fingerprint == graph.dossier_fingerprint
