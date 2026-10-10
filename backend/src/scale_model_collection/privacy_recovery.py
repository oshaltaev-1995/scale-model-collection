"""Host-only erasure-journal replay and privacy-quarantine release tooling."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select

from scale_model_collection.account_erasure import permanently_erase_account
from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.erasure_journal import (
    ErasureJournal,
    ErasureJournalError,
    JournalConfiguration,
    S3ErasureJournal,
)
from scale_model_collection.models import ExportJob, User
from scale_model_collection.portable_export import expire_export
from scale_model_collection.privacy_quarantine import (
    PrivacyQuarantineError,
    enter_privacy_quarantine,
    privacy_quarantine_active,
    read_privacy_quarantine,
    release_privacy_quarantine,
)
from scale_model_collection.storage import ObjectStorage, build_object_storage


class PrivacyRecoveryError(RuntimeError):
    """A restore cannot be reconciled or safely released."""


@dataclass(frozen=True)
class PrivacyRecoveryEvidence:
    format_version: int
    status: str
    quarantine_operation_id: str
    journal_sha256: str
    journal_mandate_count: int
    mandates_reapplied: int
    mandates_already_absent: int
    expired_exports_cleaned: int
    journaled_users_remaining: int
    reconciled_at: str


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


async def _cleanup_expired_exports(
    database: Database,
    storage: ObjectStorage,
    *,
    now: datetime,
) -> int:
    async with database.sessions() as session:
        rows = list(
            (
                await session.execute(
                    select(
                        ExportJob.id,
                        ExportJob.owner_user_id,
                        ExportJob.expires_at,
                    ).where(
                        ExportJob.expires_at.is_not(None),
                        ExportJob.expires_at <= now,
                        ExportJob.storage_key.is_not(None),
                    )
                )
            ).all()
        )
    cleaned = 0
    for export_id, owner_user_id, expires_at in rows:
        if expires_at is None:
            continue
        result = await expire_export(
            database.sessions,
            storage,
            export_id=export_id,
            owner_user_id=owner_user_id,
            expected_expiry=expires_at,
        )
        if result == "export-expired":
            cleaned += 1
    return cleaned


async def reconcile_privacy_restore(
    database: Database,
    storage: ObjectStorage,
    journal: ErasureJournal,
    settings: Settings,
    *,
    marker: Path,
    evidence_path: Path,
    now: datetime | None = None,
) -> PrivacyRecoveryEvidence:
    if not privacy_quarantine_active(str(marker)):
        raise PrivacyRecoveryError("privacy quarantine must be active before replay")
    quarantine = read_privacy_quarantine(marker)
    inventory = await journal.inventory()
    reapplied = 0
    absent = 0
    for mandate in inventory.mandates:
        result = await permanently_erase_account(
            database.sessions,
            storage,
            settings,
            user_id=mandate.user_id,
            confirmation=f"ERASE:{mandate.user_id}",
            operator_label="journal-replay",
            reason=f"immutable-mandate:{mandate.operation_id}",
            now=mandate.mandated_at,
        )
        if result.already_erased:
            absent += 1
        else:
            reapplied += 1
    current_time = now or datetime.now(UTC)
    cleaned = await _cleanup_expired_exports(database, storage, now=current_time)
    user_ids = sorted({mandate.user_id for mandate in inventory.mandates})
    async with database.sessions() as session:
        remaining = (
            0
            if not user_ids
            else int(
                await session.scalar(
                    select(func.count()).select_from(User).where(User.id.in_(user_ids))
                )
                or 0
            )
        )
        due_exports = int(
            await session.scalar(
                select(func.count())
                .select_from(ExportJob)
                .where(
                    ExportJob.expires_at.is_not(None),
                    ExportJob.expires_at <= current_time,
                    ExportJob.storage_key.is_not(None),
                )
            )
            or 0
        )
    if remaining or due_exports:
        raise PrivacyRecoveryError("privacy reconciliation postconditions failed")
    evidence = PrivacyRecoveryEvidence(
        format_version=1,
        status="verified",
        quarantine_operation_id=quarantine["operation_id"],
        journal_sha256=inventory.sha256,
        journal_mandate_count=len(inventory.mandates),
        mandates_reapplied=reapplied,
        mandates_already_absent=absent,
        expired_exports_cleaned=cleaned,
        journaled_users_remaining=remaining,
        reconciled_at=current_time.isoformat(),
    )
    _atomic_json(evidence_path, asdict(evidence))
    return evidence


def _read_evidence(path: Path) -> PrivacyRecoveryEvidence:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        evidence = PrivacyRecoveryEvidence(**value)
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise PrivacyRecoveryError("privacy reconciliation evidence is invalid") from exc
    if evidence.format_version != 1 or evidence.status != "verified":
        raise PrivacyRecoveryError("privacy reconciliation evidence is not verified")
    return evidence


async def release_reconciled_privacy_restore(
    database: Database,
    journal: ErasureJournal,
    *,
    marker: Path,
    evidence_path: Path,
) -> None:
    quarantine = read_privacy_quarantine(marker)
    evidence = _read_evidence(evidence_path)
    if evidence.quarantine_operation_id != quarantine["operation_id"]:
        raise PrivacyRecoveryError("privacy evidence belongs to another quarantine operation")
    inventory = await journal.inventory()
    if evidence.journal_sha256 != inventory.sha256 or evidence.journal_mandate_count != len(
        inventory.mandates
    ):
        raise PrivacyRecoveryError("journal changed after privacy reconciliation")
    user_ids = sorted({mandate.user_id for mandate in inventory.mandates})
    async with database.sessions() as session:
        remaining = (
            0
            if not user_ids
            else int(
                await session.scalar(
                    select(func.count()).select_from(User).where(User.id.in_(user_ids))
                )
                or 0
            )
        )
        due_exports = int(
            await session.scalar(
                select(func.count())
                .select_from(ExportJob)
                .where(
                    ExportJob.expires_at.is_not(None),
                    ExportJob.expires_at <= datetime.now(UTC),
                    ExportJob.storage_key.is_not(None),
                )
            )
            or 0
        )
    if remaining or due_exports:
        raise PrivacyRecoveryError("privacy release postconditions no longer hold")
    release_privacy_quarantine(marker)


async def _run(arguments: argparse.Namespace) -> dict[str, object]:
    marker = Path(arguments.marker)
    if arguments.command == "enter":
        return {
            "status": "privacy-quarantined",
            **enter_privacy_quarantine(marker, entered_at=datetime.now(UTC)),
        }
    settings = get_settings()
    journal = S3ErasureJournal(JournalConfiguration.from_environment())
    await journal.verify_bucket_contract()
    if arguments.command == "journal-smoke":
        user_id = UUID(arguments.synthetic_user_id)
        mandate = await journal.append(
            operation_id=uuid4(), user_id=user_id, mandated_at=datetime.now(UTC)
        )
        await journal.assert_delete_denied(mandate=mandate)
        await journal.assert_anonymous_denied(mandate=mandate)
        inventory = await journal.inventory()
        return {
            "status": "verified",
            "bucket_contract": "object-lock-compliance-730d",
            "delete_denied": True,
            "anonymous_access_denied": True,
            "journal_mandate_count": len(inventory.mandates),
            "journal_sha256": inventory.sha256,
            "smoke_operation_id": str(mandate.operation_id),
        }
    if arguments.command == "journal-verify":
        verified_mandate = await journal.get(operation_id=UUID(arguments.operation_id))
        if verified_mandate is None:
            raise PrivacyRecoveryError("journal operation does not exist")
        await journal.assert_delete_denied(mandate=verified_mandate)
        await journal.assert_anonymous_denied(mandate=verified_mandate)
        inventory = await journal.inventory()
        return {
            "status": "verified",
            "bucket_contract": "object-lock-compliance-730d",
            "delete_denied": True,
            "anonymous_access_denied": True,
            "journal_mandate_count": len(inventory.mandates),
            "journal_sha256": inventory.sha256,
            "operation_id": str(verified_mandate.operation_id),
        }
    database = Database(settings.database_url.get_secret_value())
    try:
        if arguments.command == "reconcile":
            evidence = await reconcile_privacy_restore(
                database,
                build_object_storage(settings),
                journal,
                settings,
                marker=marker,
                evidence_path=Path(arguments.evidence),
            )
            return asdict(evidence)
        if arguments.command == "release":
            await release_reconciled_privacy_restore(
                database,
                journal,
                marker=marker,
                evidence_path=Path(arguments.evidence),
            )
            return {"status": "privacy-quarantine-released"}
        raise PrivacyRecoveryError("unsupported privacy recovery command")
    finally:
        await database.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Privacy-quarantined restore reconciliation")
    parser.add_argument(
        "--marker",
        default="/var/lib/omaverstas/privacy-quarantine/active",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("enter")
    smoke = subcommands.add_parser("journal-smoke")
    smoke.add_argument("--synthetic-user-id", required=True)
    verify = subcommands.add_parser("journal-verify")
    verify.add_argument("--operation-id", required=True)
    reconcile = subcommands.add_parser("reconcile")
    reconcile.add_argument("--evidence", required=True)
    release = subcommands.add_parser("release")
    release.add_argument("--evidence", required=True)
    try:
        result = asyncio.run(_run(parser.parse_args()))
        print(json.dumps(result, sort_keys=True, default=str))
        return 0
    except (
        ErasureJournalError,
        PrivacyQuarantineError,
        PrivacyRecoveryError,
        ValueError,
    ) as exc:
        print(f"privacy recovery failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
