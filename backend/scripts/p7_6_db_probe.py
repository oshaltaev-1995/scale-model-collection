"""Synthetic PostgreSQL contract operations; never target manual development data."""

# ruff: noqa: S101 - this is a fail-fast test probe, not application runtime code

import asyncio
import os
import time
from pathlib import Path

import psycopg
from sqlalchemy.engine import make_url
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from scale_model_collection.database import Database


def connection() -> psycopg.Connection[tuple[object, ...]]:
    """Open a bounded connection without logging the credential-bearing URL."""

    parsed = make_url(
        os.environ["SMC_DATABASE_MIGRATION_URL"]
        if os.environ.get("P76_MIGRATE")
        else os.environ["SMC_DATABASE_URL"]
    )
    return psycopg.connect(
        host=parsed.host,
        port=parsed.port,
        dbname=parsed.database,
        user=parsed.username,
        password=parsed.password,
        connect_timeout=3,
        autocommit=True,
    )


def require_denied(conn: psycopg.Connection[tuple[object, ...]], statement: str) -> None:
    try:
        conn.execute(statement)
    except psycopg.errors.InsufficientPrivilege:
        return
    raise AssertionError("runtime role unexpectedly accepted privileged SQL")


def role_check() -> None:
    with connection() as conn:
        assert conn.execute("SELECT current_user").fetchone() == ("smc_runtime",)
        require_denied(conn, "CREATE TABLE public.p76_forbidden (id integer)")
        require_denied(conn, "CREATE DATABASE p76_forbidden")
        require_denied(conn, "CREATE ROLE p76_forbidden")
        conn.execute("INSERT INTO public.p76_probe(label) VALUES ('created')")
        conn.execute("UPDATE public.p76_probe SET label = 'updated' WHERE id = 1")
        assert conn.execute("SELECT label FROM public.p76_probe WHERE id = 1").fetchone() == (
            "updated",
        )
        conn.execute("DELETE FROM public.p76_probe WHERE id = 1")
        assert conn.execute("SELECT count(*) FROM public.p76_probe").fetchone() == (0,)


def prepare_role_check() -> None:
    with connection() as conn:
        conn.execute(
            "CREATE TABLE public.p76_probe (id bigserial PRIMARY KEY, label text NOT NULL)"
        )


def cleanup_role_check() -> None:
    with connection() as conn:
        conn.execute("DROP TABLE public.p76_probe")


def seed_marker() -> None:
    with connection() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS public.p76_marker (id integer PRIMARY KEY, label text NOT NULL)"
        )
        conn.execute(
            "INSERT INTO public.p76_marker(id, label) VALUES (76, 'synthetic-only') "
            "ON CONFLICT (id) DO NOTHING"
        )


def verify_marker() -> None:
    with connection() as conn:
        assert conn.execute(
            "SELECT count(*) FROM public.p76_marker WHERE id = 76 AND label = 'synthetic-only'"
        ).fetchone() == (1,)


def capacity_check() -> None:
    held: list[psycopg.Connection[tuple[object, ...]]] = []
    exhausted = False
    try:
        for _ in range(60):
            try:
                held.append(connection())
            except psycopg.OperationalError as error:
                assert "remaining connection slots are reserved" in str(error).lower(), (
                    "connection failed for an unrelated reason"
                )
                exhausted = True
                break
        assert exhausted, "PostgreSQL accepted more than its 50-connection contract"
        assert 40 <= len(held) < 50, f"unexpected connection bound: {len(held)}"
    finally:
        for conn in held:
            conn.close()
    with connection() as conn:
        assert conn.execute("SELECT 1").fetchone() == (1,)


async def pool_check() -> None:
    database = Database(os.environ["SMC_DATABASE_URL"], pool_size=1, max_overflow=0, pool_timeout=1)
    try:
        async with database.engine.connect():
            try:
                async with database.engine.connect():
                    raise AssertionError("pool unexpectedly exceeded its configured cap")
            except PoolTimeoutError:
                pass
        await database.check_connection()
    finally:
        await database.dispose()


async def restart_check() -> None:
    database = Database(os.environ["SMC_DATABASE_URL"], pool_size=1, max_overflow=0, pool_timeout=3)
    try:
        await database.check_connection()
        print("READY", flush=True)
        marker = Path("/tmp/p76-postgres-restarted")  # noqa: S108 - isolated test container
        deadline = time.monotonic() + 45
        while not await asyncio.to_thread(marker.exists):
            if time.monotonic() > deadline:
                raise TimeoutError("database restart signal not received")
            await asyncio.sleep(0.2)
        await database.check_connection()
        print("RECOVERED", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    mode = os.environ["P76_PROBE_MODE"]
    if mode == "role":
        role_check()
    elif mode == "prepare":
        prepare_role_check()
    elif mode == "cleanup":
        cleanup_role_check()
    elif mode == "seed":
        seed_marker()
    elif mode == "verify":
        verify_marker()
    elif mode == "pool":
        asyncio.run(pool_check())
    elif mode == "capacity":
        capacity_check()
    elif mode == "restart":
        asyncio.run(restart_check())
    else:
        raise ValueError("Unknown isolated DB probe mode")
    print(f"PASS {mode}", flush=True)


if __name__ == "__main__":
    main()
