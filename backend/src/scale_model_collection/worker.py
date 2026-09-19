"""Separate durable-worker process entry point."""

import asyncio

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.email import build_email_service
from scale_model_collection.jobs import Worker
from scale_model_collection.logging import configure_logging
from scale_model_collection.storage import build_object_storage


async def main() -> None:
    settings = get_settings()
    if settings.process_role != "worker":
        raise RuntimeError("SMC_PROCESS_ROLE=worker is required for the worker process")
    configure_logging(level=settings.log_level, use_json=bool(settings.log_json))
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size or 3,
        max_overflow=settings.db_max_overflow if settings.db_max_overflow is not None else 2,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    try:
        worker = Worker(
            database.sessions,
            settings,
            build_email_service(settings),
            build_object_storage(settings),
        )
        await worker.run_forever()
    finally:
        await database.dispose()


if __name__ == "__main__":
    asyncio.run(main())
