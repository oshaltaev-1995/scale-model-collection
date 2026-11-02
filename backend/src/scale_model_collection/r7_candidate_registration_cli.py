"""Bounded operator transport for the R7C candidate-registration service."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import cast
from uuid import UUID

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.r7_candidate_registration import (
    R7CandidateRegistrationCommand,
    R7CandidateRegistrationError,
    R7CandidateRegistrationService,
)
from scale_model_collection.storage import S3ObjectStorage

CONFIRMATION = "REGISTER EXACT R7 CANDIDATE"
RECEIPT_ENVIRONMENT_VARIABLE = "SMC_R7_TEMPORARY_RECEIPT_TOKEN"
REQUEST_FIELDS = frozenset(
    {
        "catalogue_item_id",
        "content_kind",
        "expected_item_facts_fingerprint",
        "external_result_id",
        "factual_visual_qa_result_id",
        "generation_packet_id",
        "idempotency_key",
        "job_id",
        "operation_version",
        "output_byte_size",
        "output_checksum",
        "output_media_type",
        "prototype_granularity",
        "qa_set_fingerprint",
        "render_attempt_id",
        "rights_set_fingerprint",
        "subject_identity_version_id",
        "technical_qa_result_id",
    }
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-r7-register-candidate")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    return parser


def _uuid(value: object, field: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a UUID") from exc


def _digest(value: object, field: str) -> bytes:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{field} must be a lowercase SHA-256 hex digest")
    try:
        decoded = bytes.fromhex(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be a lowercase SHA-256 hex digest") from exc
    if value != value.lower() or len(decoded) != 32:
        raise ValueError(f"{field} must be a lowercase SHA-256 hex digest")
    return decoded


def load_command(path: Path, *, receipt_token: str) -> R7CandidateRegistrationCommand:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("request must be a JSON object")
    payload = cast(dict[str, object], raw)
    if frozenset(payload) != REQUEST_FIELDS:
        raise ValueError("request fields do not match the R7C command allowlist")
    byte_size = payload["output_byte_size"]
    if isinstance(byte_size, bool) or not isinstance(byte_size, int):
        raise ValueError("output_byte_size must be an integer")
    granularity = payload["prototype_granularity"]
    if granularity is not None and not isinstance(granularity, str):
        raise ValueError("prototype_granularity must be a string or null")
    strings = (
        "operation_version",
        "output_media_type",
        "content_kind",
    )
    if any(not isinstance(payload[field], str) for field in strings):
        raise ValueError("operation_version, output_media_type and content_kind must be strings")
    return R7CandidateRegistrationCommand(
        idempotency_key=_uuid(payload["idempotency_key"], "idempotency_key"),
        operation_version=cast(str, payload["operation_version"]),
        job_id=_uuid(payload["job_id"], "job_id"),
        subject_identity_version_id=_uuid(
            payload["subject_identity_version_id"], "subject_identity_version_id"
        ),
        generation_packet_id=_uuid(payload["generation_packet_id"], "generation_packet_id"),
        render_attempt_id=_uuid(payload["render_attempt_id"], "render_attempt_id"),
        external_result_id=_uuid(payload["external_result_id"], "external_result_id"),
        catalogue_item_id=_uuid(payload["catalogue_item_id"], "catalogue_item_id"),
        expected_item_facts_fingerprint=_digest(
            payload["expected_item_facts_fingerprint"],
            "expected_item_facts_fingerprint",
        ),
        output_checksum=_digest(payload["output_checksum"], "output_checksum"),
        output_byte_size=byte_size,
        output_media_type=cast(str, payload["output_media_type"]),
        rights_set_fingerprint=_digest(payload["rights_set_fingerprint"], "rights_set_fingerprint"),
        technical_qa_result_id=_uuid(payload["technical_qa_result_id"], "technical_qa_result_id"),
        factual_visual_qa_result_id=_uuid(
            payload["factual_visual_qa_result_id"], "factual_visual_qa_result_id"
        ),
        qa_set_fingerprint=_digest(payload["qa_set_fingerprint"], "qa_set_fingerprint"),
        content_kind=cast(str, payload["content_kind"]),
        prototype_granularity=granularity,
        temporary_object_receipt_token=receipt_token,
    )


async def _run(args: argparse.Namespace) -> int:
    if not args.apply or args.confirm != CONFIRMATION:
        raise SystemExit(f"registration requires --apply --confirm '{CONFIRMATION}'")
    receipt_token = os.environ.get(RECEIPT_ENVIRONMENT_VARIABLE, "")
    if not receipt_token:
        raise SystemExit(f"{RECEIPT_ENVIRONMENT_VARIABLE} is required")
    try:
        command = load_command(args.request, receipt_token=receipt_token)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"invalid R7C request: {exc}") from exc
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        storage = S3ObjectStorage(settings)
        service = R7CandidateRegistrationService(database.sessions, storage, settings)
        try:
            result = await service.register(command)
        except R7CandidateRegistrationError as exc:
            print(json.dumps({"ok": False, "code": exc.code}, sort_keys=True))
            return 2
        print(
            json.dumps(
                {
                    "catalogue_media_id": str(result.catalogue_media_id),
                    "ok": True,
                    "processing_job_id": str(result.processing_job_id),
                    "processing_state": result.processing_state,
                    "registration_id": str(result.registration_id),
                    "registration_state": result.registration_state,
                },
                sort_keys=True,
            )
        )
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
