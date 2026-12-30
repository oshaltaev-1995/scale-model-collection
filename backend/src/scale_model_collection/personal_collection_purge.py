"""Explicit host-only, exact-manifest personal-item purge; preserves the account.

The operator stops backend/worker and waits out existing upload grants before apply.
The root-only manifest must be retained beside backups and replayed under restore
quarantine before old content is exposed. It contains identifiers/keys, never item
contents. There is deliberately no HTTP endpoint or automatic worker entry point.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidTag
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Base, Database
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    Collection,
    CollectionItem,
    CustomEvent,
    Disposition,
    ExportJob,
    ImportJob,
    ImportRow,
    JobStatus,
    Media,
    MediaDerivative,
    PackagingRecord,
    PortableRestoreJob,
    PublicItemComment,
    ShareLink,
    User,
    UserStatus,
    Valuation,
)
from scale_model_collection.privacy_quarantine import read_privacy_quarantine
from scale_model_collection.security import decrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageNotFound, build_object_storage
from scale_model_collection.sync_uploads import unclaimed_keys

PERSONAL_JOB_KINDS = frozenset(
    {
        "process_media",
        "expire_media_upload",
        "expire_sync_upload",
        "delete_media_objects",
        "purge_collection_item",
        "parse_import",
        "preview_import",
        "apply_import",
        "expire_import",
        "generate_export",
        "expire_export",
        "inspect_restore",
        "apply_restore",
        "expire_restore",
    }
)
TARGET_MODELS: tuple[Any, ...] = (CollectionItem, Media, ImportJob, ExportJob, PortableRestoreJob)
ITEM_HISTORY_AUDIT_MODELS: dict[str, Any] = {
    "packaging_record": PackagingRecord,
    "valuation": Valuation,
    "disposition": Disposition,
    "custom_event": CustomEvent,
}


class PersonalPurgeRefused(RuntimeError):
    """Nothing is broadened when an exact manifest or safety boundary is invalid."""


class PersonalPurgeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: int = Field(default=1, ge=1, le=1)
    operation_id: UUID
    owner_user_id: UUID
    default_collection_id: UUID
    # Content-free row identities/version stamps detect changes between dry-run/apply.
    rows: dict[str, list[dict[str, str]]]
    object_keys: list[str]
    extra_object_keys: list[str] = Field(default_factory=list)
    counts: dict[str, int]

    def fingerprint(self) -> str:
        body = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(body.encode()).hexdigest()


class PersonalPurgeReplay(BaseModel):
    """Protected exclusion mandate retained independently of database backups."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    version: int = Field(default=1, ge=1, le=1)
    operation_id: UUID
    owner_user_id: UUID
    item_ids: list[UUID]
    object_keys: list[str]

    def fingerprint(self) -> str:
        body = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(body.encode()).hexdigest()


def replay_manifest(manifest: PersonalPurgeManifest) -> PersonalPurgeReplay:
    return PersonalPurgeReplay(
        operation_id=manifest.operation_id,
        owner_user_id=manifest.owner_user_id,
        item_ids=[UUID(row["id"]) for row in manifest.rows["collection_items"]],
        object_keys=manifest.object_keys,
    )


def _row_version(row: Any) -> dict[str, str]:
    timestamp = getattr(row, "updated_at", getattr(row, "created_at", None))
    if not isinstance(timestamp, datetime):
        raise PersonalPurgeRefused("unsupported inventory row version")
    return {"id": str(row.id), "updated_at": timestamp.isoformat()}


async def _owner(session: AsyncSession, owner_user_id: UUID) -> User:
    owner = await session.get(User, owner_user_id)
    if (
        owner is None
        or not owner.is_owner_admin
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at is not None
    ):
        raise PersonalPurgeRefused("exact active Owner Admin account required")
    default = await session.get(Collection, owner.default_collection_id)
    if default is None or default.owner_user_id != owner.id or not default.is_default:
        raise PersonalPurgeRefused("owned default Collection must remain intact")
    return owner


async def personal_purge_manifest(
    session: AsyncSession,
    settings: Settings,
    *,
    owner_user_id: UUID,
    operation_id: UUID,
    extra_object_keys: list[str] | None = None,
) -> PersonalPurgeManifest:
    """Read-only inventory of all personal states and exact recoverable copies."""

    owner = await _owner(session, owner_user_id)
    rows: dict[str, list[dict[str, str]]] = {}
    extras = sorted(set(extra_object_keys or []))
    keys: set[str] = set(extras)
    keys.update(await unclaimed_keys(session, owner_user_id))
    counts: Counter[str] = Counter()
    ids: set[str] = set()
    for model in TARGET_MODELS:
        found = list(
            await session.scalars(
                select(model).where(model.owner_user_id == owner_user_id).order_by(model.id)
            )
        )
        rows[model.__tablename__] = [_row_version(row) for row in found]
        counts[model.__tablename__] = len(found)
        ids.update(str(row.id) for row in found)
        for row in found:
            if isinstance(row, CollectionItem):
                counts[f"lifecycle:{row.lifecycle_status}"] += 1
                counts[f"holding_role:{row.holding_role}"] += 1
                counts["archived"] += int(row.archived_at is not None)
                counts["recently_deleted"] += int(row.deleted_at is not None)
            elif isinstance(row, Media):
                keys.add(row.quarantine_storage_key)
                if row.original_storage_key:
                    keys.add(row.original_storage_key)
                # Also covers processing writes interrupted before adoption.
                keys.add(f"originals/{owner_user_id}/{row.id}/original")
                keys.update(
                    f"derivatives/{owner_user_id}/{row.id}/v1/{kind}.webp"
                    for kind in ("thumbnail", "gallery", "detail")
                )
            elif isinstance(row, ExportJob):
                if row.storage_key:
                    keys.add(row.storage_key)
                keys.update(
                    f"exports/{owner_user_id}/{row.id}/{filename}"
                    for filename in (
                        "collection-export.zip",
                        "collection-readable.xlsx",
                        "account-data-export.zip",
                    )
                )
            else:
                keys.add(row.source_storage_key)
    media_ids = [UUID(row["id"]) for row in rows["media"]]
    keys.update(
        await session.scalars(
            select(MediaDerivative.storage_key).where(MediaDerivative.media_id.in_(media_ids))
        )
    )
    counts["media_derivatives"] = int(
        await session.scalar(
            select(func.count())
            .select_from(MediaDerivative)
            .where(MediaDerivative.media_id.in_(media_ids))
        )
        or 0
    )
    rows["media_derivatives"] = [
        _row_version(row)
        for row in await session.scalars(
            select(MediaDerivative)
            .where(MediaDerivative.media_id.in_(media_ids))
            .order_by(MediaDerivative.id)
        )
    ]
    rows["import_rows"] = [
        _row_version(row)
        for row in await session.scalars(
            select(ImportRow).where(ImportRow.owner_user_id == owner_user_id).order_by(ImportRow.id)
        )
    ]
    counts["import_rows"] = int(
        await session.scalar(
            select(func.count())
            .select_from(ImportRow)
            .where(ImportRow.owner_user_id == owner_user_id)
        )
        or 0
    )
    item_ids = [UUID(row["id"]) for row in rows["collection_items"]]
    # Capture the child identities while their owner/item foreign keys still exist.
    for model in ITEM_HISTORY_AUDIT_MODELS.values():
        history_rows = [
            _row_version(row)
            for row in await session.scalars(
                select(model)
                .where(
                    model.owner_user_id == owner_user_id,
                    model.collection_item_id.in_(item_ids),
                )
                .order_by(model.id)
            )
        ]
        rows[model.__tablename__] = history_rows
        counts[model.__tablename__] = len(history_rows)
    rows["item_share_links"] = [
        _row_version(row)
        for row in await session.scalars(
            select(ShareLink)
            .where(
                ShareLink.owner_user_id == owner_user_id, ShareLink.collection_item_id.in_(item_ids)
            )
            .order_by(ShareLink.id)
        )
    ]
    rows["public_item_comments"] = [
        _row_version(row)
        for row in await session.scalars(
            select(PublicItemComment)
            .where(PublicItemComment.collection_item_id.in_(item_ids))
            .order_by(PublicItemComment.id)
        )
    ]
    for table in Base.metadata.tables.values():
        if "collection_item_id" in table.c and table.name not in counts:
            counts[table.name] = int(
                await session.scalar(
                    select(func.count())
                    .select_from(table)
                    .where(table.c.collection_item_id.in_(item_ids))
                )
                or 0
            )
    selected_jobs = []
    jobs = await session.scalars(
        select(BackgroundJob)
        .where(
            BackgroundJob.kind.in_(PERSONAL_JOB_KINDS),
            BackgroundJob.payload_encrypted.is_not(None),
        )
        .order_by(BackgroundJob.id)
    )
    for job in jobs:
        try:
            payload = decrypt_job_payload(
                job.payload_encrypted or b"", job_id=str(job.id), settings=settings
            )
        except (InvalidTag, ValueError) as exc:
            raise PersonalPurgeRefused("personal job payload cannot be safely scoped") from exc
        target_ids = {
            str(payload.get(key, ""))
            for key in ("item_id", "media_id", "import_id", "export_id", "restore_id")
        }
        if str(payload.get("owner_user_id", "")) == str(owner_user_id) or ids & target_ids:
            if str(payload.get("owner_user_id", "")) != str(owner_user_id):
                raise PersonalPurgeRefused("personal job owner/target mismatch")
            selected_jobs.append(_row_version(job))
            counts[f"jobs:{job.status}"] += 1
    rows["background_jobs"] = selected_jobs
    counts["background_jobs"] = len(selected_jobs)
    if any(
        not any(
            key.startswith(f"{namespace}/{owner_user_id}/")
            for namespace in (
                "quarantine",
                "originals",
                "derivatives",
                "imports",
                "exports",
                "restores",
            )
        )
        for key in keys
    ):
        raise PersonalPurgeRefused("object key is outside the exact owner's personal namespaces")
    counts["exact_object_keys"] = len(keys)
    return PersonalPurgeManifest(
        operation_id=operation_id,
        owner_user_id=owner.id,
        default_collection_id=owner.default_collection_id,
        rows=rows,
        object_keys=sorted(keys),
        extra_object_keys=extras,
        counts=dict(sorted(counts.items())),
    )


async def apply_personal_purge(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    manifest: PersonalPurgeManifest,
    confirmation: str,
    writes_stopped_at: datetime,
    operator: str,
) -> dict[str, object]:
    """Verify exact dry-run, delete/verify exact keys, then use canonical FK cascades.

    A storage failure rolls back all DB changes. Reapplying the same protected
    manifest retries missing keys safely. A committed retry cannot include new items.
    """

    fingerprint = manifest.fingerprint()
    if confirmation != f"PURGE-PERSONAL-ITEMS:{manifest.owner_user_id}:{fingerprint}":
        raise PersonalPurgeRefused("exact owner and manifest confirmation required")
    if not operator.strip() or len(operator) > 100:
        raise PersonalPurgeRefused("bounded operator label required")
    if writes_stopped_at.tzinfo is None or utcnow() < writes_stopped_at + timedelta(
        seconds=settings.s3_upload_grant_seconds + 5
    ):
        raise PersonalPurgeRefused("stop API/worker and wait out all upload grants before apply")
    async with sessions.begin() as session:
        # Operational maintenance is deliberately quiescent. These locks also fence
        # an accidental restart against the entire item/copy snapshot until commit.
        await session.execute(
            text(
                "LOCK TABLE collection_items, media, media_derivatives, import_jobs, import_rows, "
                "export_jobs, portable_restore_jobs, background_jobs IN SHARE ROW EXCLUSIVE MODE"
            )
        )
        owner = await _owner(session, manifest.owner_user_id)
        completed = await session.get(AuditEvent, manifest.operation_id)
        if completed is not None:
            if (
                completed.action != "personal_collection.operator_purged"
                or completed.target_user_id != owner.id
                or completed.metadata_json.get("manifest_sha256") != fingerprint
            ):
                raise PersonalPurgeRefused("operation identity collision")
            return {
                "status": "already_applied",
                "operation_id": str(manifest.operation_id),
                "manifest_sha256": fingerprint,
            }
        if (
            await session.scalar(
                select(BackgroundJob.id).where(BackgroundJob.status == JobStatus.RUNNING).limit(1)
            )
            is not None
        ):
            raise PersonalPurgeRefused("running jobs remain; stop/drain worker before apply")
        # Item-history writers lock the parent even when they change only a child.
        await session.execute(
            select(CollectionItem.id)
            .where(CollectionItem.owner_user_id == owner.id)
            .order_by(CollectionItem.id)
            .with_for_update()
        )
        current = await personal_purge_manifest(
            session,
            settings,
            owner_user_id=owner.id,
            operation_id=manifest.operation_id,
            extra_object_keys=manifest.extra_object_keys,
        )
        if current != manifest:
            raise PersonalPurgeRefused("dry-run manifest is stale; inspect a fresh inventory")
        objects_present = 0
        object_bytes = 0
        for key in manifest.object_keys:
            try:
                metadata = await storage.head(key=key)
            except StorageNotFound:
                pass
            else:
                objects_present += 1
                object_bytes += metadata.byte_size
            await storage.delete(key=key)
            try:
                await storage.head(key=key)
            except StorageNotFound:
                pass
            else:
                raise PersonalPurgeRefused("exact object still resolves after delete")
        # All of these source rows are owner-qualified, including import/export
        # copies which lack an item FK. No account, Collection or Catalogue delete.
        for model in (ImportJob, ExportJob, PortableRestoreJob, CollectionItem):
            await session.execute(delete(model).where(model.owner_user_id == owner.id))
        job_ids = [UUID(row["id"]) for row in manifest.rows["background_jobs"]]
        await session.execute(
            delete(BackgroundJob).where(
                BackgroundJob.id.in_(job_ids), BackgroundJob.r7_authority_payload.is_(None)
            )
        )
        resource_rows = {
            "collection_item": manifest.rows["collection_items"],
            "media": manifest.rows["media"],
            "import_job": manifest.rows["import_jobs"],
            "export_job": manifest.rows["export_jobs"],
            "portable_restore_job": manifest.rows["portable_restore_jobs"],
            "share_link": manifest.rows["item_share_links"],
            "public_item_comment": manifest.rows["public_item_comments"],
            **{
                resource_type: manifest.rows[model.__tablename__]
                for resource_type, model in ITEM_HISTORY_AUDIT_MODELS.items()
            },
        }
        for resource_type, resource_versions in resource_rows.items():
            deletion = delete(AuditEvent).where(
                AuditEvent.resource_type == resource_type,
                AuditEvent.resource_id.in_([UUID(row["id"]) for row in resource_versions]),
            )
            if resource_type in ITEM_HISTORY_AUDIT_MODELS:
                deletion = deletion.where(AuditEvent.target_user_id == owner.id)
            await session.execute(deletion)
        session.add(
            AuditEvent(
                id=manifest.operation_id,
                actor_user_id=owner.id,
                target_user_id=owner.id,
                action="personal_collection.operator_purged",
                resource_type="user",
                resource_id=owner.id,
                metadata_json={
                    "manifest_sha256": fingerprint,
                    "operator": operator,
                    "counts": manifest.counts,
                    "immediate_operator_mode": True,
                    "objects_present_before_delete": objects_present,
                    "bytes_present_before_delete": object_bytes,
                },
            )
        )
    return {
        "status": "applied",
        "operation_id": str(manifest.operation_id),
        "manifest_sha256": fingerprint,
        "counts": manifest.counts,
        "objects_present_before_delete": objects_present,
        "bytes_present_before_delete": object_bytes,
    }


async def replay_personal_purge(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    replay: PersonalPurgeReplay,
    confirmation: str,
    writes_stopped_at: datetime,
    operator: str,
) -> dict[str, object]:
    """Reconcile an old backup under quarantine, never broaden to a newer collection."""

    if confirmation != f"REPLAY-PERSONAL-ITEMS:{replay.owner_user_id}:{replay.fingerprint()}":
        raise PersonalPurgeRefused("exact replay confirmation required")
    read_privacy_quarantine(Path(settings.privacy_quarantine_marker))
    async with sessions() as session:
        current = await personal_purge_manifest(
            session,
            settings,
            owner_user_id=replay.owner_user_id,
            operation_id=uuid4(),
            extra_object_keys=replay.object_keys,
        )
    if not {UUID(row["id"]) for row in current.rows["collection_items"]}.issubset(replay.item_ids):
        raise PersonalPurgeRefused(
            "restore contains other personal items; inspect exact replay scope"
        )
    return await apply_personal_purge(
        sessions,
        storage,
        settings,
        manifest=current,
        confirmation=f"PURGE-PERSONAL-ITEMS:{current.owner_user_id}:{current.fingerprint()}",
        writes_stopped_at=writes_stopped_at,
        operator=operator,
    )


def _write_protected(path: Path, body: str) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(body + "\n")
        output.flush()
        os.fsync(output.fileno())


async def _run(args: argparse.Namespace) -> dict[str, object]:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        if args.command == "dry-run":
            async with database.sessions() as session:
                manifest = await personal_purge_manifest(
                    session,
                    settings,
                    owner_user_id=args.user_id,
                    operation_id=args.operation_id,
                    extra_object_keys=(
                        json.loads(args.extra_object_keys.read_text())
                        if args.extra_object_keys
                        else None
                    ),
                )
            replay = replay_manifest(manifest)
            _write_protected(args.replay_manifest, replay.model_dump_json(indent=2))
            _write_protected(args.manifest, manifest.model_dump_json(indent=2))
            return {
                "status": "dry_run",
                "owner_user_id": str(manifest.owner_user_id),
                "operation_id": str(manifest.operation_id),
                "counts": manifest.counts,
                "manifest_sha256": manifest.fingerprint(),
                "replay_manifest_sha256": replay.fingerprint(),
            }
        if args.command == "replay":
            replay = PersonalPurgeReplay.model_validate_json(args.manifest.read_bytes())
            return await replay_personal_purge(
                database.sessions,
                build_object_storage(settings),
                settings,
                replay=replay,
                confirmation=args.confirm,
                writes_stopped_at=args.writes_stopped_at,
                operator=args.operator,
            )
        manifest = PersonalPurgeManifest.model_validate_json(args.manifest.read_bytes())
        return await apply_personal_purge(
            database.sessions,
            build_object_storage(settings),
            settings,
            manifest=manifest,
            confirmation=args.confirm,
            writes_stopped_at=args.writes_stopped_at,
            operator=args.operator,
        )
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    dry = commands.add_parser("dry-run")
    dry.add_argument("--user-id", type=UUID, required=True)
    dry.add_argument("--operation-id", type=UUID, default=None)
    dry.add_argument("--manifest", type=Path, required=True)
    dry.add_argument("--replay-manifest", type=Path, required=True)
    dry.add_argument("--extra-object-keys", type=Path)
    apply = commands.add_parser("apply")
    apply.add_argument("--manifest", type=Path, required=True)
    apply.add_argument("--confirm", required=True)
    apply.add_argument("--writes-stopped-at", type=datetime.fromisoformat, required=True)
    apply.add_argument("--operator", required=True)
    replay_parser = commands.add_parser("replay")
    replay_parser.add_argument("--manifest", type=Path, required=True)
    replay_parser.add_argument("--confirm", required=True)
    replay_parser.add_argument("--writes-stopped-at", type=datetime.fromisoformat, required=True)
    replay_parser.add_argument("--operator", required=True)
    args = parser.parse_args()
    if args.command == "dry-run" and args.operation_id is None:
        args.operation_id = uuid4()
    print(json.dumps(asyncio.run(_run(args)), sort_keys=True))


if __name__ == "__main__":
    main()
