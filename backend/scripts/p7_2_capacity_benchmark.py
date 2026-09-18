#!/usr/bin/env python3
"""Isolated P7.2 capacity measurements against real application code paths.

This script intentionally refuses every database/bucket except the dedicated P7.2
capacity namespace. Run it through ``scripts/p7_2_capacity_benchmark.sh`` rather
than supplying ad-hoc environment values.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID, uuid4

import httpx
import xlsxwriter  # type: ignore[import-untyped]
from PIL import Image
from sqlalchemy import func, select, text, update

from scale_model_collection.config import RuntimeEnvironment, Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.import_service import apply_import_snapshot
from scale_model_collection.media_processing import process_image
from scale_model_collection.models import (
    BackgroundJob,
    Collection,
    CollectionItem,
    ExportJob,
    ImportJob,
    ImportRow,
    JobStatus,
    Media,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserStatus,
)
from scale_model_collection.portable_export import generate_export
from scale_model_collection.security import encrypt_job_payload, hash_password
from scale_model_collection.storage import build_object_storage
from scale_model_collection.xlsx_import import build_preview, inspect_tabular_source

CONFIRM_VALUE = "isolated-capacity-benchmark"
EXPECTED_DATABASE = "smc_capacity_test"
EXPECTED_BUCKET = "smc-capacity-private-media-test"
API_EMAIL = "capacity-api@example.test"
API_PASSWORD = "capacity benchmark password 2026"  # noqa: S105 - isolated synthetic account
TESTS_DIRECTORY = Path(__file__).resolve().parents[1] / "tests"


def _settings() -> Settings:
    settings = get_settings()
    database_name = urlparse(settings.database_url.get_secret_value()).path.lstrip("/")
    if os.environ.get("SMC_CAPACITY_CONFIRM") != CONFIRM_VALUE:
        raise RuntimeError("SMC_CAPACITY_CONFIRM does not authorize the isolated benchmark")
    if settings.environment is not RuntimeEnvironment.TEST:
        raise RuntimeError("capacity benchmark requires SMC_ENVIRONMENT=test")
    if database_name != EXPECTED_DATABASE:
        raise RuntimeError(f"refusing non-capacity database: {database_name!r}")
    if settings.s3_bucket != EXPECTED_BUCKET:
        raise RuntimeError(f"refusing non-capacity bucket: {settings.s3_bucket!r}")
    return settings


def _memory_kib() -> dict[str, int]:
    values = {"rss_kib": 0, "peak_rss_kib": 0}
    status = Path("/proc/self/status")
    if status.exists():
        for line in status.read_text().splitlines():
            if line.startswith("VmRSS:"):
                values["rss_kib"] = int(line.split()[1])
            elif line.startswith("VmHWM:"):
                values["peak_rss_kib"] = int(line.split()[1])
        return values
    peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    values.update(rss_kib=peak, peak_rss_kib=peak)
    return values


def _emit(payload: dict[str, Any], output: Path | None) -> None:
    encoded = json.dumps(payload, indent=2, sort_keys=True)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(encoded + "\n")
    print(encoded)


async def _create_user(
    session: Any,
    *,
    email: str,
    collection_name: str,
    password_hash: str,
    public_profile: bool = False,
) -> tuple[UUID, UUID]:
    user_id, collection_id = uuid4(), uuid4()
    session.add(
        User(
            id=user_id,
            default_collection_id=collection_id,
            email=email,
            password_hash=password_hash,
            email_verified_at=datetime.now(UTC),
            preferred_locale="en",
            preferred_currency="EUR",
            status=UserStatus.ACTIVE,
        )
    )
    # Match registration ordering: the User must exist before the default
    # Collection's owner FK can be inserted.
    await session.flush()
    session.add(
        Collection(
            id=collection_id,
            owner_user_id=user_id,
            name=collection_name,
            slug=collection_name.casefold().replace(" ", "-"),
            is_default=True,
            visibility=(
                ResourceVisibility.PUBLIC if public_profile else ResourceVisibility.PRIVATE
            ),
        )
    )
    if public_profile:
        session.add(
            PublicProfile(
                owner_user_id=user_id,
                handle="capacity-collector",
                normalized_handle="capacity-collector",
                display_name="Capacity Collector",
                bio="Synthetic benchmark identity",
                location=None,
                interests_json=[],
                links_json=[],
                status=PublicProfileStatus.ACTIVE,
            )
        )
    await session.flush()
    return user_id, collection_id


async def seed_api_dataset(items: int) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        # The Docker image copies backend/tests but intentionally does not install
        # it as a package. Import the existing deterministic fixture explicitly so
        # benchmark data stays aligned with the repository scale-test dataset.
        sys.path.insert(0, str(TESTS_DIRECTORY))
        from synthetic_collection import seed_synthetic_collection  # type: ignore[import-not-found]

        started = time.perf_counter()
        async with database.sessions.begin() as session:
            existing = await session.scalar(select(User.id).where(User.email == API_EMAIL))
            if existing is not None:
                raise RuntimeError("capacity API dataset already exists; reset the isolated stack")
            user_id, collection_id = await _create_user(
                session,
                email=API_EMAIL,
                collection_name="Capacity collection",
                password_hash=hash_password(API_PASSWORD, settings),
                public_profile=True,
            )
            seeded = await seed_synthetic_collection(
                session,
                owner_user_id=user_id,
                default_collection_id=collection_id,
                item_count=items,
            )
            await session.execute(
                update(Collection)
                .where(Collection.owner_user_id == user_id)
                .values(visibility=ResourceVisibility.PUBLIC)
            )
            first_item_id = UUID(str(seeded["first_item_id"]))
            await session.execute(
                update(CollectionItem)
                .where(CollectionItem.id == first_item_id)
                .values(visibility=ResourceVisibility.PUBLIC)
            )
        return {
            "kind": "seed",
            "items": items,
            "elapsed_seconds": time.perf_counter() - started,
            "user_id": str(user_id),
            "default_collection_id": str(collection_id),
            "public_item_id": str(first_item_id),
            **_memory_kib(),
        }
    finally:
        await database.dispose()


def _write_tabular_fixture(path: Path, rows: int, *, source_format: str) -> None:
    headers = ["Name", "Manufacturer", "Scale", "Condition", "Type", "Price", "Currency"]
    values = [
        [
            f"Imported synthetic model {index:05d}",
            f"Maker {index % 30}",
            ("1:18", "1:43", "1:64")[index % 3],
            ("mint", "excellent", "good")[index % 3],
            "purchase",
            f"{10 + index % 500}.00",
            "EUR",
        ]
        for index in range(rows)
    ]
    if source_format == "csv":
        lines = [",".join(headers)]
        lines.extend(",".join(row) for row in values)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    workbook = xlsxwriter.Workbook(path)
    sheet = workbook.add_worksheet("Inventory")
    sheet.write_row(0, 0, headers)
    for index, row in enumerate(values, start=1):
        sheet.write_row(index, 0, row)
    workbook.close()


def _mapping(source_format: str) -> dict[str, object]:
    mapping: dict[str, object] = {
        "source_format": source_format,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.model_manufacturer"},
            {"column": 3, "target": "item.scale"},
            {"column": 4, "target": "item.condition"},
            {"column": 5, "target": "acquisition.type"},
            {"column": 6, "target": "acquisition.price"},
            {"column": 7, "target": "acquisition.currency"},
        ],
        "skip_invalid_rows": False,
    }
    if source_format == "csv":
        mapping["csv_delimiter"] = "comma"
    return mapping


def _inspect_preview(
    path: Path, rows: int, source_format: str, settings: Settings
) -> dict[str, Any]:
    started = time.perf_counter()
    inspected = inspect_tabular_source(
        path,
        settings,
        source_format=source_format,
        delimiter_mode="comma" if source_format == "csv" else "auto",
    )
    inspected_seconds = time.perf_counter() - started
    started = time.perf_counter()
    preview = build_preview(
        path,
        sheet_name="CSV" if source_format == "csv" else "Inventory",
        header_row=1,
        mapping=_mapping(source_format),
        inspected=inspected,
        settings=settings,
    )
    preview_seconds = time.perf_counter() - started
    if len(preview.rows) != rows:
        raise RuntimeError("preview row count mismatch")
    return {
        "inspected_seconds": inspected_seconds,
        "preview_seconds": preview_seconds,
        "input_bytes": path.stat().st_size,
        "preview": preview,
    }


async def import_workload(rows: int, apply_rows: bool) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    email = f"capacity-import-{rows}@example.test"
    try:
        with tempfile.TemporaryDirectory(prefix="smc-capacity-import-") as directory:
            root = Path(directory)
            csv_path, xlsx_path = root / "input.csv", root / "input.xlsx"
            _write_tabular_fixture(csv_path, rows, source_format="csv")
            _write_tabular_fixture(xlsx_path, rows, source_format="xlsx")
            csv_result = _inspect_preview(csv_path, rows, "csv", settings)
            xlsx_result = _inspect_preview(xlsx_path, rows, "xlsx", settings)
            apply_seconds: float | None = None
            if apply_rows:
                preview = csv_result.pop("preview")
                xlsx_result.pop("preview")
                async with database.sessions.begin() as session:
                    user_id, collection_id = await _create_user(
                        session,
                        email=email,
                        collection_name=f"Imported {rows}",
                        password_hash="capacity-benchmark-not-authenticated",  # noqa: S106
                    )
                    import_id = uuid4()
                    now = datetime.now(UTC)
                    session.add(
                        ImportJob(
                            id=import_id,
                            owner_user_id=user_id,
                            target_collection_id=collection_id,
                            status="applying",
                            original_filename="input.csv",
                            source_storage_key=f"capacity/import/{import_id}.csv",
                            source_sha256=preview.snapshot_hash,
                            source_byte_size=csv_path.stat().st_size,
                            sheet_metadata_json=[],
                            selected_sheet="CSV",
                            header_row=1,
                            mapping_json=_mapping("csv"),
                            mapping_revision=1,
                            approved_snapshot_hash=preview.snapshot_hash,
                            approved_at=now,
                            result_summary_json={"preview_hash": preview.snapshot_hash.hex()},
                            source_expires_at=now + timedelta(days=7),
                        )
                    )
                    session.add_all(
                        [
                            ImportRow(
                                import_job_id=import_id,
                                owner_user_id=user_id,
                                mapping_revision=1,
                                source_row_number=row.source_row_number,
                                status=row.status,
                                source_json=row.source,
                                normalized_json=row.normalized,
                                issues_json=row.issues,
                            )
                            for row in preview.rows
                        ]
                    )
                started = time.perf_counter()
                async with database.sessions.begin() as session:
                    applied = await apply_import_snapshot(
                        session,
                        import_id=import_id,
                        owner_user_id=user_id,
                        expected_snapshot_hash=preview.snapshot_hash,
                    )
                apply_seconds = time.perf_counter() - started
                if applied != rows:
                    raise RuntimeError("import apply row count mismatch")
            else:
                csv_result.pop("preview")
                xlsx_result.pop("preview")
            return {
                "kind": "import",
                "rows": rows,
                "applied": apply_rows,
                "csv": csv_result,
                "xlsx": xlsx_result,
                "apply_seconds": apply_seconds,
                **_memory_kib(),
            }
    finally:
        await database.dispose()


async def export_workload(rows: int) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    storage = build_object_storage(settings)
    try:
        async with database.sessions() as session:
            user = await session.scalar(
                select(User).where(User.email == f"capacity-import-{rows}@example.test")
            )
            if user is None:
                raise RuntimeError("run the matching import workload first")
            owner_user_id = user.id
        media_input_bytes = 0
        if rows == 1_000:
            # Exercise the portable export's authoritative media-fetch path with
            # generated, non-private bytes; smaller tiers remain relational-only.
            image = Image.effect_noise((1600, 1200), 32).convert("RGB")
            buffer = BytesIO()
            image.save(buffer, "JPEG", quality=88, optimize=True)
            body = buffer.getvalue()
            media_id = uuid4()
            original_key = f"capacity/original/{media_id}.jpg"
            await storage.put(key=original_key, body=body, content_type="image/jpeg")
            async with database.sessions.begin() as session:
                item_id = await session.scalar(
                    select(CollectionItem.id)
                    .where(CollectionItem.owner_user_id == owner_user_id)
                    .order_by(CollectionItem.id)
                    .limit(1)
                )
                if item_id is None:
                    raise RuntimeError("capacity export Item missing")
                session.add(
                    Media(
                        id=media_id,
                        owner_user_id=owner_user_id,
                        collection_item_id=item_id,
                        quarantine_storage_key=f"capacity/quarantine/{media_id}.jpg",
                        original_storage_key=original_key,
                        original_filename="synthetic-export-photo.jpg",
                        declared_media_type="image/jpeg",
                        detected_media_type="image/jpeg",
                        byte_size=len(body),
                        width=1600,
                        height=1200,
                        processing_status="ready",
                        sort_order=0,
                        is_primary=True,
                        upload_expires_at=datetime.now(UTC) + timedelta(days=1),
                    )
                )
            media_input_bytes = len(body)
        results: list[dict[str, Any]] = []
        for output_kind in ("readable_xlsx", "portable_backup"):
            export_id = uuid4()
            async with database.sessions.begin() as session:
                session.add(
                    ExportJob(
                        id=export_id,
                        owner_user_id=owner_user_id,
                        scope="all",
                        output_kind=output_kind,
                        locale="en",
                        collection_id=None,
                        status="queued",
                        manifest_json={},
                        warnings_json=[],
                    )
                )
            started = time.perf_counter()
            outcome = await generate_export(
                database.sessions,
                storage,
                settings,
                export_id=export_id,
                owner_user_id=owner_user_id,
            )
            elapsed = time.perf_counter() - started
            async with database.sessions() as session:
                job = await session.get(ExportJob, export_id)
                if job is None or job.byte_size is None:
                    raise RuntimeError(f"export failed: {outcome}")
                results.append(
                    {
                        "output_kind": output_kind,
                        "elapsed_seconds": elapsed,
                        "output_bytes": job.byte_size,
                        "outcome": outcome,
                    }
                )
        return {
            "kind": "export",
            "rows": rows,
            "media_input_bytes": media_input_bytes,
            "outputs": results,
            **_memory_kib(),
        }
    finally:
        await database.dispose()


def make_image_fixtures(directory: Path) -> dict[str, Any]:
    _settings()
    directory.mkdir(parents=True, exist_ok=True)
    fixtures: list[dict[str, Any]] = []
    definitions = [
        ("typical-phone.jpg", "JPEG", (4032, 3024), "image/jpeg"),
        ("large-phone.jpg", "JPEG", (6000, 4000), "image/jpeg"),
        ("typical.png", "PNG", (3000, 2000), "image/png"),
        ("typical.heic", "HEIF", (3000, 2000), "image/heif"),
    ]
    for name, image_format, dimensions, media_type in definitions:
        path = directory / name
        image = Image.effect_noise(dimensions, 48).convert("RGB")
        try:
            if image_format == "JPEG":
                image.save(path, image_format, quality=88, optimize=True)
            elif image_format == "HEIF":
                image.save(path, image_format, quality=80)
            else:
                image.save(path, image_format, optimize=True)
        except KeyError, OSError, ValueError:
            if image_format == "HEIF":
                continue
            raise
        fixtures.append(
            {
                "path": str(path),
                "format": image_format,
                "media_type": media_type,
                "width": dimensions[0],
                "height": dimensions[1],
                "input_bytes": path.stat().st_size,
            }
        )
    return {"kind": "image-fixtures", "fixtures": fixtures}


def image_workload(path: Path, media_type: str) -> dict[str, Any]:
    settings = _settings()
    data = path.read_bytes()
    started_cpu, started = time.process_time(), time.perf_counter()
    result = process_image(data, media_type, settings)
    return {
        "kind": "image",
        "fixture": path.name,
        "input_bytes": len(data),
        "width": result.width,
        "height": result.height,
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - started_cpu,
        "derivatives": len(result.derivatives),
        "output_bytes": sum(len(row.body) for row in result.derivatives),
        **_memory_kib(),
    }


def image_concurrency(path: Path, media_type: str) -> dict[str, Any]:
    _settings()
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "image",
        "--path",
        str(path),
        "--media-type",
        media_type,
    ]
    started = time.perf_counter()
    processes = [
        subprocess.Popen(command, stdout=subprocess.PIPE, text=True)  # noqa: S603
        for _ in range(2)
    ]
    children: list[dict[str, Any]] = []
    for process in processes:
        stdout, _ = process.communicate(timeout=180)
        if process.returncode != 0:
            raise RuntimeError("concurrent image child failed")
        children.append(json.loads(stdout))
    return {
        "kind": "image-concurrency",
        "jobs": 2,
        "wall_seconds": time.perf_counter() - started,
        "combined_child_peak_rss_kib": sum(row["peak_rss_kib"] for row in children),
        "children": children,
    }


async def _load_context(database: Database) -> tuple[UUID, UUID]:
    async with database.sessions() as session:
        user = await session.scalar(select(User).where(User.email == API_EMAIL))
        if user is None:
            raise RuntimeError("capacity API dataset is missing")
        public_item_id = await session.scalar(
            select(CollectionItem.id).where(
                CollectionItem.owner_user_id == user.id,
                CollectionItem.visibility == ResourceVisibility.PUBLIC,
            )
        )
        if public_item_id is None:
            raise RuntimeError("capacity public Item is missing")
        return user.default_collection_id, public_item_id


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * percentile))))
    return ordered[index]


async def load_workload(origin: str, duration: float, concurrencies: list[int]) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        collection_id, item_id = await _load_context(database)
    finally:
        await database.dispose()
    limits = httpx.Limits(max_connections=max(concurrencies) + 10, max_keepalive_connections=50)
    async with httpx.AsyncClient(base_url=origin, timeout=10, limits=limits) as client:
        csrf = await client.get("/api/v1/auth/csrf")
        csrf.raise_for_status()
        headers = {
            "Origin": str(settings.public_app_url).rstrip("/"),
            settings.csrf_header_name: client.cookies.get(settings.csrf_cookie_name, "") or "",
        }
        login = await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": API_EMAIL, "password": API_PASSWORD},
        )
        login.raise_for_status()
        endpoints = [
            "/api/v1/collections",
            f"/api/v1/collections/{collection_id}/items?page_size=24",
            f"/api/v1/items/{item_id}",
            "/api/v1/catalogue/items?page_size=24",
            "/api/v1/public-profiles/capacity-collector",
            f"/api/v1/public-profiles/capacity-collector/items/{item_id}",
            f"/api/v1/public-profiles/capacity-collector/items/{item_id}/comments",
            "/api/v1/feed?limit=20",
            "/api/v1/notifications?page_size=20",
        ]
        tiers: list[dict[str, Any]] = []
        for concurrency in concurrencies:
            latencies: list[float] = []
            statuses: dict[str, int] = {}
            stop_at = time.perf_counter() + duration

            async def client_loop(
                offset: int,
                *,
                tier_stop_at: float = stop_at,
                tier_latencies: list[float] = latencies,
                tier_statuses: dict[str, int] = statuses,
                tier_concurrency: int = concurrency,
            ) -> None:
                request_number = offset
                while time.perf_counter() < tier_stop_at:
                    path = endpoints[request_number % len(endpoints)]
                    started = time.perf_counter()
                    try:
                        response = await client.get(path)
                        status_key = str(response.status_code)
                    except httpx.HTTPError:
                        status_key = "transport_error"
                    tier_latencies.append(time.perf_counter() - started)
                    tier_statuses[status_key] = tier_statuses.get(status_key, 0) + 1
                    request_number += tier_concurrency

            started = time.perf_counter()
            await asyncio.gather(*(client_loop(index) for index in range(concurrency)))
            elapsed = time.perf_counter() - started
            errors = sum(count for status, count in statuses.items() if status != "200")
            tiers.append(
                {
                    "concurrency": concurrency,
                    "duration_seconds": elapsed,
                    "requests": len(latencies),
                    "requests_per_second": len(latencies) / elapsed,
                    "errors": errors,
                    "error_rate": errors / len(latencies) if latencies else 1.0,
                    "status_counts": statuses,
                    "p50_ms": statistics.median(latencies) * 1000,
                    "p95_ms": _percentile(latencies, 0.95) * 1000,
                    "p99_ms": _percentile(latencies, 0.99) * 1000,
                }
            )
        return {"kind": "api-load", "endpoint_count": len(endpoints), "tiers": tiers}


async def database_inventory() -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session:
            database_bytes = int(
                await session.scalar(text("SELECT pg_database_size(current_database())")) or 0
            )
            rows = (
                await session.execute(
                    text(
                        """
                        SELECT c.relname,
                               pg_relation_size(c.oid) AS table_bytes,
                               pg_indexes_size(c.oid) AS index_bytes,
                               pg_total_relation_size(c.oid) AS total_bytes
                        FROM pg_class c
                        JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE n.nspname = 'public' AND c.relkind = 'r'
                        ORDER BY pg_total_relation_size(c.oid) DESC
                        LIMIT 20
                        """
                    )
                )
            ).mappings()
            active_connections = int(
                await session.scalar(
                    text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
                )
                or 0
            )
            max_connections = int(await session.scalar(text("SHOW max_connections")) or 0)
            shared_buffers = str(await session.scalar(text("SHOW shared_buffers")))
            item_count = int(
                await session.scalar(select(func.count()).select_from(CollectionItem)) or 0
            )
        return {
            "kind": "database-inventory",
            "database_bytes": database_bytes,
            "collection_items": item_count,
            "active_connections": active_connections,
            "max_connections": max_connections,
            "shared_buffers": shared_buffers,
            "largest_relations": [dict(row) for row in rows],
        }
    finally:
        await database.dispose()


async def seed_queue(jobs: int) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session:
            owner_id = await session.scalar(select(User.id).where(User.email == API_EMAIL))
        if owner_id is None:
            raise RuntimeError("capacity API user missing")
        now = datetime.now(UTC)
        async with database.sessions.begin() as session:
            for index in range(jobs):
                job_id = uuid4()
                if index % 2 == 0:
                    kind = "process_media"
                    payload: dict[str, object] = {
                        "media_id": str(uuid4()),
                        "owner_user_id": str(owner_id),
                    }
                else:
                    kind = "send_verification_email"
                    payload = {
                        "recipient": f"capacity-{index}@example.test",
                        "locale": "en",
                        "link": "http://127.0.0.1:14300/en/verify-email?token=synthetic",
                        "expires_at": (now + timedelta(minutes=10)).isoformat(),
                    }
                session.add(
                    BackgroundJob(
                        id=job_id,
                        kind=kind,
                        payload_encrypted=encrypt_job_payload(
                            payload, job_id=str(job_id), settings=settings
                        ),
                        idempotency_key=f"capacity-backlog:{index}:{job_id}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=settings.worker_max_attempts,
                        run_after=now,
                    )
                )
        return {"kind": "queue-seed", "jobs": jobs}
    finally:
        await database.dispose()


async def wait_queue(timeout_seconds: float) -> dict[str, Any]:
    settings = _settings()
    database = Database(settings.database_url.get_secret_value())
    started = time.perf_counter()
    try:
        while True:
            async with database.sessions() as session:
                statuses = {
                    str(status): int(count)
                    for status, count in (
                        await session.execute(
                            select(BackgroundJob.status, func.count())
                            .where(BackgroundJob.idempotency_key.like("capacity-backlog:%"))
                            .group_by(BackgroundJob.status)
                        )
                    ).all()
                }
            pending = sum(
                statuses.get(status, 0)
                for status in (JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.RETRY_WAIT)
            )
            if pending == 0:
                return {
                    "kind": "queue-drain",
                    "elapsed_seconds": time.perf_counter() - started,
                    "statuses": statuses,
                }
            if time.perf_counter() - started > timeout_seconds:
                raise RuntimeError(f"queue did not drain: {statuses}")
            await asyncio.sleep(0.25)
    finally:
        await database.dispose()


def environment_inventory() -> dict[str, Any]:
    settings = _settings()
    return {
        "kind": "environment",
        "timestamp": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "logical_cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "database": urlparse(settings.database_url.get_secret_value()).path.lstrip("/"),
        "bucket": settings.s3_bucket,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("self-check")
    subparsers.add_parser("environment")
    seed = subparsers.add_parser("seed")
    seed.add_argument("--items", type=int, default=5_000)
    imports = subparsers.add_parser("import")
    imports.add_argument("--rows", type=int, required=True)
    imports.add_argument("--preview-only", action="store_true")
    exports = subparsers.add_parser("export")
    exports.add_argument("--rows", type=int, required=True)
    fixtures = subparsers.add_parser("make-image-fixtures")
    fixtures.add_argument("--directory", type=Path, required=True)
    image = subparsers.add_parser("image")
    image.add_argument("--path", type=Path, required=True)
    image.add_argument("--media-type", required=True)
    concurrent = subparsers.add_parser("image-concurrency")
    concurrent.add_argument("--path", type=Path, required=True)
    concurrent.add_argument("--media-type", required=True)
    load = subparsers.add_parser("load")
    load.add_argument("--origin", default="http://backend:8000")
    load.add_argument("--duration", type=float, default=60)
    load.add_argument("--concurrency", default="1,5,10,25,50")
    subparsers.add_parser("database-inventory")
    queue = subparsers.add_parser("queue-seed")
    queue.add_argument("--jobs", type=int, default=40)
    wait = subparsers.add_parser("queue-wait")
    wait.add_argument("--timeout", type=float, default=180)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.command == "self-check":
        settings = _settings()
        payload = {
            "kind": "self-check",
            "safe": True,
            "database": urlparse(settings.database_url.get_secret_value()).path.lstrip("/"),
            "bucket": settings.s3_bucket,
        }
    elif args.command == "environment":
        payload = environment_inventory()
    elif args.command == "seed":
        payload = asyncio.run(seed_api_dataset(args.items))
    elif args.command == "import":
        payload = asyncio.run(import_workload(args.rows, not args.preview_only))
    elif args.command == "export":
        payload = asyncio.run(export_workload(args.rows))
    elif args.command == "make-image-fixtures":
        payload = make_image_fixtures(args.directory)
    elif args.command == "image":
        payload = image_workload(args.path, args.media_type)
    elif args.command == "image-concurrency":
        payload = image_concurrency(args.path, args.media_type)
    elif args.command == "load":
        payload = asyncio.run(
            load_workload(
                args.origin,
                args.duration,
                [int(value) for value in args.concurrency.split(",")],
            )
        )
    elif args.command == "database-inventory":
        payload = asyncio.run(database_inventory())
    elif args.command == "queue-seed":
        payload = asyncio.run(seed_queue(args.jobs))
    elif args.command == "queue-wait":
        payload = asyncio.run(wait_queue(args.timeout))
    else:
        raise RuntimeError("unsupported command")
    _emit(payload, args.output)


if __name__ == "__main__":
    main()
