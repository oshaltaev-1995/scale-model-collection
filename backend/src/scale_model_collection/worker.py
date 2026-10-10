"""Separate durable-worker process entry point."""

import asyncio
import logging
import os
import signal
from pathlib import Path

from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.email import build_email_service
from scale_model_collection.jobs import Worker
from scale_model_collection.logging import configure_logging
from scale_model_collection.privacy_quarantine import privacy_quarantine_active
from scale_model_collection.storage import build_object_storage

LOGGER = logging.getLogger("scale_model_collection.worker")


def _write_instance_file(path: str, worker_id: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(worker_id + "\n")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _remove_instance_file(path: str, worker_id: str) -> None:
    identity_file = Path(path)
    try:
        if identity_file.read_text(encoding="utf-8").rstrip("\n") == worker_id:
            identity_file.unlink(missing_ok=True)
    except OSError:
        pass


async def _watch_privacy_quarantine(settings: Settings, stop_event: asyncio.Event) -> None:
    marker = settings.privacy_quarantine_marker
    if marker is None:
        await asyncio.Future()
    while not stop_event.is_set():
        if privacy_quarantine_active(marker):
            LOGGER.error(
                "worker stopped by privacy quarantine", extra={"event": "privacy.quarantine"}
            )
            stop_event.set()
            return
        await asyncio.sleep(1)


async def main() -> None:
    settings = get_settings()
    if settings.process_role != "worker":
        raise RuntimeError("SMC_PROCESS_ROLE=worker is required for the worker process")
    configure_logging(level=settings.log_level, use_json=bool(settings.log_json))
    if privacy_quarantine_active(settings.privacy_quarantine_marker):
        raise RuntimeError("worker is disabled by privacy quarantine")
    database = Database(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size or 3,
        max_overflow=settings.db_max_overflow if settings.db_max_overflow is not None else 2,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    worker: Worker | None = None
    try:
        worker = Worker(
            database.sessions,
            settings,
            build_email_service(settings),
            build_object_storage(settings),
        )
        _write_instance_file(settings.worker_instance_file, worker.worker_id)
        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        for requested_signal in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(requested_signal, stop_event.set)
            except NotImplementedError:  # pragma: no cover - Unix production path is supported.
                signal.signal(
                    requested_signal, lambda *_: loop.call_soon_threadsafe(stop_event.set)
                )
        worker_task = asyncio.create_task(worker.run_forever(stop_event))
        quarantine_task = asyncio.create_task(_watch_privacy_quarantine(settings, stop_event))
        stop_task = asyncio.create_task(stop_event.wait())
        done, _ = await asyncio.wait(
            {worker_task, stop_task, quarantine_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if worker_task in done:
            stop_task.cancel()
            quarantine_task.cancel()
            await asyncio.gather(stop_task, quarantine_task, return_exceptions=True)
            await worker_task
        else:
            LOGGER.info(
                "worker shutdown requested",
                extra={
                    "event": "worker.shutdown_requested",
                    "worker_id": worker.worker_id,
                    "duration_ms": settings.worker_shutdown_grace_seconds * 1000,
                },
            )
            try:
                await asyncio.wait_for(worker_task, timeout=settings.worker_shutdown_grace_seconds)
            except TimeoutError:
                LOGGER.error(
                    "worker shutdown grace expired",
                    extra={
                        "event": "worker.shutdown_expired",
                        "worker_id": worker.worker_id,
                    },
                )
                worker_task.cancel()
                await asyncio.gather(worker_task, return_exceptions=True)
            quarantine_task.cancel()
            await asyncio.gather(quarantine_task, return_exceptions=True)
    finally:
        if worker is not None:
            await asyncio.to_thread(
                _remove_instance_file, settings.worker_instance_file, worker.worker_id
            )
        await database.dispose()


if __name__ == "__main__":
    asyncio.run(main())
