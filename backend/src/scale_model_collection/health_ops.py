"""Read-only operator health diagnostics; public probes remain intentionally minimal."""

import argparse
import asyncio
import json
import sys

from scale_model_collection.config import Settings
from scale_model_collection.database import Database, SchemaNotReadyError
from scale_model_collection.email import (
    BrevoEmailService,
    YandexPostboxEmailService,
    build_email_service,
)
from scale_model_collection.schema import supported_schema_revision
from scale_model_collection.storage import build_object_storage
from scale_model_collection.worker_ops import worker_availability


async def collect_health(*, strict: bool) -> tuple[dict[str, str], int]:
    settings = Settings()
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    statuses = {"database": "unavailable", "email": "not_checked", "storage": "not_checked"}
    statuses["worker"] = "unavailable"
    try:
        try:
            await database.check_readiness(
                expected_revision=supported_schema_revision(),
                timeout_seconds=settings.health_readiness_timeout_seconds,
            )
            statuses["database"] = "ready"
        except SchemaNotReadyError:
            statuses["database"] = "incompatible_schema"
            return statuses, 1
        except Exception:
            return statuses, 1
        availability = await worker_availability(
            database.sessions, stale_seconds=settings.worker_stale_seconds
        )
        statuses["worker"] = str(availability["status"])
        if strict:
            if not settings.storage_configured:
                statuses["storage"] = "not_configured"
            else:
                try:
                    await build_object_storage(settings).check_readiness(
                        timeout_seconds=settings.health_readiness_timeout_seconds
                    )
                    statuses["storage"] = "ready"
                except Exception:
                    statuses["storage"] = "unavailable"
            email = build_email_service(settings)
            if isinstance(email, BrevoEmailService):
                try:
                    await email.check_readiness()
                    statuses["email"] = "ready"
                except Exception:
                    statuses["email"] = "unverified"
            elif isinstance(email, YandexPostboxEmailService):
                try:
                    await email.check_readiness()
                    statuses["email"] = "configured"
                except Exception:
                    statuses["email"] = "unverified"
            else:
                statuses["email"] = "not_configured"
        required = {statuses["database"], statuses["worker"]}
        if strict:
            required.update({statuses["storage"], statuses["email"]})
        return statuses, 0 if required <= {"ready", "available", "configured"} else 2
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS dependency health diagnostics")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="require verified database, accepting worker, storage and email",
    )
    args = parser.parse_args(argv)
    try:
        statuses, exit_code = asyncio.run(collect_health(strict=args.strict))
    except Exception:
        print("health diagnostics failed", file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(statuses, indent=2, sort_keys=True))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
