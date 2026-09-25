"""Read-only operational status for the initial one-host deployment."""

import argparse
import asyncio
import json
from typing import Any

from sqlalchemy import text

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database, SchemaNotReadyError
from scale_model_collection.health_ops import collect_health
from scale_model_collection.schema import supported_schema_revision
from scale_model_collection.worker_ops import queue_status, worker_availability

DB_CONNECTION_WARNING_PERCENT = 70.0
DB_CONNECTION_CRITICAL_PERCENT = 90.0
BACKLOG_WARNING_SECONDS = 300
BACKLOG_CRITICAL_SECONDS = 1_800


def _integer_metric(value: object) -> int:
    return value if isinstance(value, int) else 0


async def database_operational_signals(database: Database) -> dict[str, int | float]:
    """Use runtime-safe aggregate PostgreSQL queries; expose no host, name, or SQL text."""

    async with database.sessions() as session:
        used = int(await session.scalar(text("SELECT count(*) FROM pg_stat_activity")) or 0)
        maximum = int(await session.scalar(text("SHOW max_connections")) or 0)
        size = int(await session.scalar(text("SELECT pg_database_size(current_database())")) or 0)
    return {
        "connections_used": used,
        "connections_max": maximum,
        "connections_percent": round(used / maximum * 100, 2) if maximum else 0.0,
        "size_bytes": size,
    }


async def collect_operational_status(
    *, strict: bool = False, settings: Settings | None = None
) -> tuple[dict[str, Any], int]:
    settings = settings or Settings()
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    result: dict[str, Any] = {
        "database": {"status": "unavailable"},
        "providers": {
            "email": "activation_pending",
            "storage": "activation_pending",
        },
        "resources": "run_host_status",
        "status": "critical",
        "worker": {"status": "unavailable"},
    }
    level = 0
    try:
        try:
            await database.check_readiness(
                expected_revision=supported_schema_revision(),
                timeout_seconds=settings.health_readiness_timeout_seconds,
            )
        except SchemaNotReadyError:
            result["database"] = {"status": "incompatible_schema"}
            return result, 2
        except Exception:
            return result, 2
        db_signals = await database_operational_signals(database)
        db_percent = float(db_signals["connections_percent"])
        if db_percent >= DB_CONNECTION_CRITICAL_PERCENT:
            level = 2
            db_status = "critical"
        elif db_percent >= DB_CONNECTION_WARNING_PERCENT:
            level = 1
            db_status = "warning"
        else:
            db_status = "ready"
        result["database"] = {"status": db_status, **db_signals}

        queue = await queue_status(database.sessions, stale_seconds=settings.worker_stale_seconds)
        availability = await worker_availability(
            database.sessions, stale_seconds=settings.worker_stale_seconds
        )
        worker_status = str(availability["status"])
        oldest = queue["oldest_pending_age_seconds"]
        if worker_status != "available" or _integer_metric(queue["expired_leases"]) > 0:
            level = 2
        elif isinstance(oldest, int) and oldest >= BACKLOG_CRITICAL_SECONDS:
            level = 2
        elif (
            isinstance(oldest, int)
            and oldest >= BACKLOG_WARNING_SECONDS
            or _integer_metric(queue["overdue_retries"]) > 0
            or _integer_metric(queue["recent_dead_jobs"]) > 0
        ):
            level = max(level, 1)
        result["worker"] = {"status": worker_status, "queue": queue}
    except Exception:
        return result, 3
    finally:
        await database.dispose()

    if settings.environment in {RuntimeEnvironment.LOCAL, RuntimeEnvironment.TEST}:
        result["providers"] = {"email": "offline_fixture", "storage": "offline_fixture"}
    if strict:
        provider_statuses, provider_exit = await collect_health(strict=True)
        result["providers"] = {
            "email": provider_statuses["email"],
            "storage": provider_statuses["storage"],
        }
        if settings.environment is not RuntimeEnvironment.PRODUCTION or provider_exit:
            level = 2
    result["status"] = ("healthy", "degraded", "critical")[level]
    return result, level


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS operational status")
    parser.add_argument("--strict-production-ready", action="store_true")
    args = parser.parse_args(argv)
    try:
        result, exit_code = asyncio.run(
            collect_operational_status(strict=args.strict_production_ready)
        )
    except Exception:
        print(json.dumps({"status": "unavailable"}))
        raise SystemExit(3) from None
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
