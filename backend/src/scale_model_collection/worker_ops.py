"""Read-only operator visibility for the PostgreSQL background-job worker."""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.jobs import database_now
from scale_model_collection.models import BackgroundJob, JobStatus, WorkerInstance, WorkerState


async def worker_availability(
    sessions: async_sessionmaker[AsyncSession],
    *,
    stale_seconds: int,
    worker_id: str | None = None,
) -> dict[str, object]:
    """Report accepting-worker availability using the P7.10 database clock contract."""

    async with sessions() as session:
        now = await database_now(session)
        statement = select(WorkerInstance)
        if worker_id is not None:
            statement = statement.where(WorkerInstance.worker_id == worker_id)
        workers = (await session.execute(statement)).scalars().all()
    stale_before = now - timedelta(seconds=stale_seconds)
    accepting = sum(
        worker.state == WorkerState.RUNNING and worker.last_heartbeat_at >= stale_before
        for worker in workers
    )
    return {
        "scope": "instance" if worker_id is not None else "aggregate",
        "status": "available" if accepting else "unavailable",
    }


async def queue_status(
    sessions: async_sessionmaker[AsyncSession], *, stale_seconds: int
) -> dict[str, object]:
    """Return aggregate queue and heartbeat state without payloads or credentials."""

    async with sessions() as session:
        now = await database_now(session)
        status_rows = await session.execute(
            select(BackgroundJob.status, func.count()).group_by(BackgroundJob.status)
        )
        counts = {status.value: 0 for status in JobStatus}
        counts.update({str(status): int(count) for status, count in status_rows})
        expired_leases = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.status == JobStatus.RUNNING,
                    BackgroundJob.lease_expires_at < now,
                )
            )
            or 0
        )
        active_leases = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.status == JobStatus.RUNNING,
                    BackgroundJob.lease_expires_at >= now,
                )
            )
            or 0
        )
        overdue_retries = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.status == JobStatus.RETRY_WAIT,
                    BackgroundJob.run_after < now,
                )
            )
            or 0
        )
        oldest = await session.scalar(
            select(func.min(BackgroundJob.created_at)).where(
                BackgroundJob.status.in_(
                    [JobStatus.QUEUED, JobStatus.RETRY_WAIT, JobStatus.RUNNING]
                )
            )
        )
        oldest_dead = await session.scalar(
            select(func.min(BackgroundJob.completed_at)).where(
                BackgroundJob.status == JobStatus.DEAD
            )
        )
        recent_dead = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.status == JobStatus.DEAD,
                    BackgroundJob.completed_at >= now - timedelta(hours=24),
                )
            )
            or 0
        )
        workers = (await session.execute(select(WorkerInstance))).scalars().all()
    stale_before = now - timedelta(seconds=stale_seconds)
    worker_counts = {"healthy": 0, "stale": 0, "stopped": 0}
    for worker in workers:
        if worker.state == WorkerState.STOPPED:
            worker_counts["stopped"] += 1
        elif worker.last_heartbeat_at < stale_before:
            worker_counts["stale"] += 1
        else:
            worker_counts["healthy"] += 1
    return {
        "active_leases": active_leases,
        "database_time": now.isoformat(),
        "expired_leases": expired_leases,
        "jobs": counts,
        "oldest_pending_age_seconds": (
            max(0, int((now - oldest).total_seconds())) if isinstance(oldest, datetime) else None
        ),
        "oldest_dead_age_seconds": (
            max(0, int((now - oldest_dead).total_seconds()))
            if isinstance(oldest_dead, datetime)
            else None
        ),
        "overdue_retries": overdue_retries,
        "recent_dead_jobs": recent_dead,
        "workers": worker_counts,
    }


async def failed_jobs(
    sessions: async_sessionmaker[AsyncSession], *, limit: int
) -> list[dict[str, object]]:
    """Return bounded dead-job metadata; encrypted payloads and lease tokens stay private."""

    async with sessions() as session:
        rows = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.status == JobStatus.DEAD)
                    .order_by(BackgroundJob.completed_at.desc(), BackgroundJob.id.desc())
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
    return [
        {
            "attempts": row.attempts,
            "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            "created_at": row.created_at.isoformat(),
            "error": row.last_error_summary,
            "id": str(row.id),
            "kind": row.kind,
            "max_attempts": row.max_attempts,
            "updated_at": row.updated_at.isoformat(),
        }
        for row in rows
    ]


async def _run(args: argparse.Namespace) -> dict[str, Any] | list[dict[str, object]]:
    settings = Settings()
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    try:
        if args.command == "status":
            return await queue_status(
                database.sessions, stale_seconds=settings.worker_stale_seconds
            )
        if args.command in {"availability", "health"}:
            worker_id = None
            if args.command == "health":
                try:
                    worker_id = (
                        await asyncio.to_thread(
                            Path(args.instance_file).read_text, encoding="utf-8"
                        )
                    ).rstrip("\n")
                except OSError:
                    return {"scope": "instance", "status": "unavailable"}
                if not worker_id:
                    return {"scope": "instance", "status": "unavailable"}
            return await worker_availability(
                database.sessions,
                stale_seconds=settings.worker_stale_seconds,
                worker_id=worker_id,
            )
        return await failed_jobs(database.sessions, limit=args.limit)
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS worker operations")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="show queue and worker heartbeat summary")
    subparsers.add_parser("availability", help="check aggregate accepting-worker availability")
    health = subparsers.add_parser("health", help="check this worker process heartbeat")
    health.add_argument("--instance-file", default=None)
    failed = subparsers.add_parser("failed", help="show bounded dead-job metadata")
    failed.add_argument("--limit", type=int, default=20, choices=range(1, 101))
    args = parser.parse_args(argv)
    if args.command == "health" and args.instance_file is None:
        args.instance_file = Settings().worker_instance_file
    try:
        result = asyncio.run(_run(args))
    except Exception:
        print("worker operations failed: database unavailable", file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(result, indent=2, sort_keys=True))
    if (
        args.command in {"availability", "health"}
        and isinstance(result, dict)
        and result["status"] != "available"
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
