"""Seed and verify one synthetic R7H.1 packet for the local INFRA-2B restore drill."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, DBAPIError

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.database import Database
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AuthorityKind,
    R7CreateJobCommand,
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7OperationRequest,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_factual_dossier_fingerprint,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7GenerationPacket,
    R7OperationActor,
    R7SubjectIdentityVersion,
)

_LIBPQ_TARGET_OVERRIDES = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")


@dataclass(frozen=True)
class FixtureIdentity:
    item_id: UUID
    job_id: UUID
    packet_id: UUID


async def _actor(
    database: Database,
    *,
    actor_kind: R7ActorKind,
    authority_kind: R7AuthorityKind,
    operation_kind: R7OperationKind,
    user_id: UUID | None = None,
    identity: str | None = None,
) -> R7OperationActor:
    async with database.sessions.begin() as session:
        actor = R7OperationActor(
            actor_kind=actor_kind,
            authority_kind=authority_kind,
            user_id=user_id,
            non_user_identity=identity,
            operation_kind=operation_kind,
            audit_correlation_id=uuid4(),
        )
        session.add(actor)
        await session.flush([actor])
        return actor


def _transition(
    *, job_id: UUID, current: str, target: str, version: int, authorization: str
) -> R7OperationRequest:
    return R7OperationRequest(
        operation_kind=R7OperationKind.JOB_TRANSITION,
        job_id=job_id,
        resource_kind=R7ResourceKind.JOB,
        resource_id=job_id,
        expected_state=current,
        target_state=target,
        expected_version=version,
        idempotency_key=uuid4(),
        request_fingerprint=canonical_sha256(
            {"job_id": str(job_id), "current": current, "target": target, "version": version}
        ),
        authorization_reference=authorization,
        audit_correlation_id=uuid4(),
    )


async def _seed(database: Database) -> FixtureIdentity:
    owner_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_owner_admin, "
                "is_catalogue_reviewer) VALUES "
                "(:owner, :collection, :email, 'synthetic', 'en', 'EUR', 'active', true, true)"
            ),
            {
                "owner": owner_id,
                "collection": collection_id,
                "email": f"infra2b-r7-{owner_id}@example.test",
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:collection, :owner, 'INFRA-2B R7', :slug, true)"
            ),
            {"collection": collection_id, "owner": owner_id, "slug": f"infra2b-{owner_id}"},
        )

    async with database.sessions.begin() as session:
        mutations = CatalogueMutationService(session)
        manufacturer = await mutations.create_manufacturer(f"INFRA-2B maker {uuid4()}")
        item = await mutations.create_item(
            manufacturer_id=manufacturer.id,
            name=f"INFRA-2B restored R7 item {uuid4()}",
        )
        item_id = item.id
        item_fingerprint = item_facts_fingerprint(item)

    create_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_CREATE,
        user_id=owner_id,
    )
    owner_transition = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        user_id=owner_id,
    )
    service_transition = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.JOB_TRANSITION,
        identity="r7-orchestrator",
    )
    subject_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.SUBJECT_RECORD,
        user_id=owner_id,
    )
    packet_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.PACKET_RECORD,
        user_id=owner_id,
    )
    repository = R7FoundationRepository()
    authorization = f"infra2b-local-restore:{owner_id}"
    async with database.sessions.begin() as session:
        create = await session.get(R7OperationActor, create_actor.id)
        owner = await session.get(R7OperationActor, owner_transition.id)
        service = await session.get(R7OperationActor, service_transition.id)
        if create is None or owner is None or service is None:
            raise RuntimeError("INFRA-2B R7 fixture actors disappeared")
        job = (
            await repository.create_job(
                session,
                actor=create,
                command=R7CreateJobCommand(
                    catalogue_item_id=item_id,
                    authorized_owner_user_id=owner_id,
                    idempotency_key=uuid4(),
                    manifest_version="infra2b-local-restore-v1",
                    manifest_fingerprint=canonical_sha256({"item_id": str(item_id)}),
                    authorization_reference=authorization,
                    authorization_fingerprint=canonical_sha256(
                        {"owner_id": str(owner_id), "purpose": "local_restore"}
                    ),
                    expected_item_facts_fingerprint=item_fingerprint,
                    attempt_ceiling=3,
                    request_fingerprint=canonical_sha256(
                        {"item_id": str(item_id), "operation": "local_restore"}
                    ),
                    audit_correlation_id=uuid4(),
                ),
            )
        ).resource
        await repository.transition(
            session,
            actor=owner,
            request=_transition(
                job_id=job.id,
                current=R7JobState.DRAFT,
                target=R7JobState.READY,
                version=1,
                authorization=authorization,
            ),
        )
        await repository.transition(
            session,
            actor=service,
            request=_transition(
                job_id=job.id,
                current=R7JobState.READY,
                target=R7JobState.RUNNING,
                version=2,
                authorization=authorization,
            ),
        )
        subject = R7SubjectIdentityVersion(
            job_id=job.id,
            catalogue_item_id=item_id,
            version_number=1,
            normalized_identity="INFRA-2B restored R7 subject",
            granularity="exact_modification",
            facts_fingerprint=item_fingerprint,
            identity_fingerprint=canonical_sha256(
                {"item_id": str(item_id), "fixture": "infra2b-local-restore"}
            ),
            identity_json={
                "canonical_name": "INFRA-2B restored R7 subject",
                "colour": "blue",
                "manufacturer": "OMA synthetic fixture",
                "model_number": "INFRA2B-R7",
                "scale": "1:43",
            },
            created_by_actor_id=subject_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(subject)
        await session.flush([subject])

        packet_id = uuid4()
        packet_json: dict[str, object] = {
            "content_kind": "prototype_illustration",
            "prototype_granularity": "exact_modification",
            "rendering_instructions": {
                "background": "transparent",
                "instruction": "Render the exact synthetic vehicle facts.",
                "negative_constraints": ["no text", "no people", "no reference pixels"],
                "view": "front_three_quarter",
            },
            "output_constraints": {
                "allowed_media_types": ["image/png", "image/jpeg", "image/webp"],
                "max_bytes": 20_000_000,
                "max_height": 8192,
                "max_width": 8192,
            },
        }
        packet_checksum = canonical_sha256(packet_json)
        dossier_json: dict[str, object] = {
            "catalogue_item_facts_fingerprint": item_fingerprint.hex(),
            "declaration": "no_third_party_reference_pixels_supplied",
            "packet_checksum": packet_checksum.hex(),
            "packet_id": str(packet_id),
            "required_facts": dict(subject.identity_json),
            "schema_version": 1,
            "subject_identity_fingerprint": subject.identity_fingerprint.hex(),
            "subject_identity_version_id": str(subject.id),
            "target_granularity": "exact_modification",
            "target_view": "front_three_quarter",
        }
        dossier_fingerprint = canonical_factual_dossier_fingerprint(dossier_json)
        packet = R7GenerationPacket(
            id=packet_id,
            job_id=job.id,
            subject_identity_version_id=subject.id,
            packet_version=1,
            packet_checksum=packet_checksum,
            instruction_checksum=canonical_sha256(packet_json["rendering_instructions"]),
            transformation_description="Synthetic text-only local restore packet.",
            sanitized_for_provider=True,
            evidence_mode=R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY,
            evidence_mode_version=1,
            platform_reference_pixels_supplied=False,
            owner_external_reference_use_declared=False,
            factual_dossier_schema_version=1,
            factual_dossier_fingerprint=dossier_fingerprint,
            factual_dossier_json=dossier_json,
            packet_json=packet_json,
            created_by_actor_id=packet_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(packet)
        await session.flush([packet])

    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, packet_actor.id)
        if actor is None:
            raise RuntimeError("INFRA-2B packet actor disappeared")
        await repository.seal_generation_packet(
            session,
            actor=actor,
            job_id=job.id,
            packet_id=packet_id,
            audit_correlation_id=uuid4(),
        )
    return FixtureIdentity(item_id=item_id, job_id=job.id, packet_id=packet_id)


async def _verify(database: Database, packet_id: UUID) -> dict[str, object]:
    expected_functions = {
        "r7_factual_dossier_fingerprint(uuid)",
        "r7_packet_evidence_fingerprint(uuid)",
        "r7h1_packet_evidence_is_valid(uuid)",
    }
    expected_constraints = {
        "ck_r7_packet_evidence_mode",
        "ck_r7_packet_evidence_mode_version",
        "ck_r7_packet_evidence_shape",
    }
    async with database.sessions() as session:
        packet = await session.get(R7GenerationPacket, packet_id)
        if packet is None or packet.assembly_state != "sealed":
            raise RuntimeError("restored R7 fixture packet is absent or unsealed")
        functions = {
            row[0]
            for row in (
                await session.execute(
                    text(
                        "SELECT oid::regprocedure::text FROM pg_proc "
                        "WHERE oid::regprocedure::text = ANY(:functions)"
                    ),
                    {"functions": sorted(expected_functions)},
                )
            )
        }
        trigger = (
            await session.execute(
                text(
                    "SELECT tgenabled FROM pg_trigger "
                    "WHERE tgrelid = 'r7_generation_packets'::regclass "
                    "AND tgname = 'trg_r7_generation_packets_seal_only' AND NOT tgisinternal"
                )
            )
        ).scalar_one_or_none()
        constraints = {
            name: validated
            for name, validated in (
                await session.execute(
                    text(
                        "SELECT conname, convalidated FROM pg_constraint "
                        "WHERE conrelid = 'r7_generation_packets'::regclass "
                        "AND conname = ANY(:constraints)"
                    ),
                    {"constraints": sorted(expected_constraints)},
                )
            )
        }
        fingerprint = await session.scalar(
            text("SELECT r7_packet_evidence_fingerprint(:packet_id)"),
            {"packet_id": packet_id},
        )
        evidence_valid = await session.scalar(
            text("SELECT r7h1_packet_evidence_is_valid(:packet_id)"),
            {"packet_id": packet_id},
        )
    if functions != expected_functions:
        raise RuntimeError(f"restored R7 functions differ: {sorted(functions)}")
    if trigger != "O":
        raise RuntimeError(f"restored R7 seal trigger is not enabled: {trigger!r}")
    if constraints != {name: True for name in expected_constraints}:
        raise RuntimeError(f"restored R7 constraints differ: {constraints!r}")
    if fingerprint != packet.reference_set_fingerprint or evidence_valid is not True:
        raise RuntimeError("restored R7 packet evidence is not valid")

    protection = ""
    async with database.sessions.begin() as session:
        try:
            async with session.begin_nested():
                await session.execute(
                    text(
                        "UPDATE r7_generation_packets "
                        "SET evidence_mode = 'licensed_visual_conditioning' WHERE id = :packet_id"
                    ),
                    {"packet_id": packet_id},
                )
        except DBAPIError as error:
            protection = str(error.orig)
        unchanged = await session.scalar(
            text("SELECT evidence_mode FROM r7_generation_packets WHERE id = :packet_id"),
            {"packet_id": packet_id},
        )
    if (
        "immutable packet" not in protection
        or unchanged != R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY
    ):
        raise RuntimeError("restored R7 immutable-packet protection did not reject the operation")
    return {
        "constraints": sorted(constraints),
        "evidence_valid": True,
        "functions": sorted(functions),
        "immutable_update_rejected": True,
        "packet_id": str(packet_id),
        "trigger_enabled": trigger,
    }


def _validated_database_url(command: str) -> str:
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("INFRA-2B fixture requires SMC_ENVIRONMENT=test")
    conflicting = [
        variable for variable in _LIBPQ_TARGET_OVERRIDES if os.environ.get(variable, "").strip()
    ]
    if conflicting:
        raise RuntimeError(
            "INFRA-2B fixture client target override is not allowed: " + ", ".join(conflicting)
        )
    raw_url = os.environ.get("SMC_DATABASE_URL", "")
    try:
        parsed = make_url(raw_url)
        port = parsed.port
    except (ArgumentError, TypeError, ValueError) as error:
        raise RuntimeError("INFRA-2B fixture database target is invalid") from error
    expected = {
        "seed": ("source-db", "smc_p713_source_test"),
        "verify": ("restore-db", "smc_p713_restore_test"),
    }.get(command)
    if expected is None:
        raise RuntimeError("INFRA-2B fixture command target is unknown")
    expected_host, expected_database = expected
    if (
        parsed.drivername != "postgresql+psycopg"
        or parsed.username != "smc_migration"
        or parsed.host != expected_host
        or port != 5432
        or parsed.database != expected_database
        or bool(parsed.query)
    ):
        raise RuntimeError(f"INFRA-2B fixture database target is not allowed for {command}")
    return raw_url


async def _run(arguments: argparse.Namespace) -> None:
    database = Database(_validated_database_url(arguments.command))
    try:
        if arguments.command == "seed":
            fixture = await _seed(database)
            result: dict[str, object] = {
                "item_id": str(fixture.item_id),
                "job_id": str(fixture.job_id),
                "packet_id": str(fixture.packet_id),
                "status": "seeded",
            }
        else:
            result = {"status": "verified"} | await _verify(database, arguments.packet_id)
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("seed")
    verify = subparsers.add_parser("verify")
    verify.add_argument("--packet-id", type=UUID, required=True)
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
