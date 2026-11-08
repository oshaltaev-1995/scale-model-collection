"""Offline, disposable PostgreSQL contract verification; never uses manual data."""

# ruff: noqa: S101 - this is a fail-fast offline smoke test

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "compose.postgres.contract.yaml"
sys.path.insert(0, str(ROOT))

from scripts.operational_schema_head import (  # noqa: E402
    EXPECTED_RELEASE_SCHEMA_HEAD,
    require_expected_database_current,
    require_expected_repository_head,
)

CURRENT_REVISION = EXPECTED_RELEASE_SCHEMA_HEAD


def run(*command: str, env: dict[str, str], capture: bool = False) -> str:
    result = subprocess.run(  # noqa: S603 - fixed local Docker CLI and controlled arguments
        command,
        cwd=ROOT,
        env=env,
        check=False,
        capture_output=capture,
        text=True,
        timeout=900,
    )
    if result.returncode:
        detail = result.stderr or ""
        for key in (
            "SMC_HOST_DB_ADMIN_PASSWORD_FILE",
            "SMC_HOST_DB_RUNTIME_PASSWORD_FILE",
            "SMC_HOST_DB_MIGRATION_PASSWORD_FILE",
        ):
            secret_path = Path(env[key])
            if secret_path.exists():
                detail = detail.replace(secret_path.read_text(), "[redacted]")
        raise RuntimeError(f"isolated command failed ({result.returncode}): {detail[-4000:]}")
    return result.stdout.strip() if capture else ""


def expect_failure(*command: str, env: dict[str, str], reason: str) -> None:
    result = subprocess.run(  # noqa: S603 - fixed isolated Docker command
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0, "unsafe operation unexpectedly succeeded"
    assert reason in result.stderr.lower(), "failure was not for the expected safety reason"


def main() -> None:
    require_expected_repository_head(ROOT / "backend")
    project = f"smc-p76-{uuid4().hex[:10]}"
    with tempfile.TemporaryDirectory(prefix="smc-p76-") as temporary:
        folder = Path(temporary)
        assert folder.stat().st_mode & 0o077 == 0, "fixture directory must be private"
        backup = folder / "backups"
        backup.mkdir(mode=0o700)
        files = {}
        for role in ("admin", "runtime", "migration"):
            path = folder / f"{role}.secret"
            path.write_text(secrets.token_urlsafe(40) + ":@/%+")
            # P7.9 stages owner-only host files to a postgres-owned tmpfs
            # before the official entrypoint drops privileges.
            path.chmod(0o600)
            files[role] = str(path)
        env = os.environ.copy()
        env.update(
            SMC_POSTGRES_DB="smc_p76_test",
            SMC_HOST_DB_ADMIN_PASSWORD_FILE=files["admin"],
            SMC_HOST_DB_RUNTIME_PASSWORD_FILE=files["runtime"],
            SMC_HOST_DB_MIGRATION_PASSWORD_FILE=files["migration"],
            SMC_DB_BACKUP_DIR=str(backup),
        )
        base = ("docker", "compose", "-p", project, "-f", str(COMPOSE))

        def compose(*args: str, capture: bool = False) -> str:
            return run(*base, *args, env=env, capture=capture)

        print(f"P7.6 isolated Compose project: {project}", flush=True)
        try:
            topology = json.loads(compose("config", "--format", "json", capture=True))
            postgres = topology["services"]["postgres"]
            assert not postgres.get("ports"), "PostgreSQL must not publish a host port"
            assert topology["networks"]["database"]["internal"]
            print("PASS no public DB port and internal-only network", flush=True)

            try:
                compose("up", "-d", "--wait", "postgres")
            except RuntimeError as error:
                startup_logs = compose("logs", "--no-color", "postgres", capture=True)
                raise RuntimeError(
                    f"isolated PostgreSQL startup failed: {startup_logs[-4000:]}"
                ) from error
            compose("build", "db-client")
            settings = compose(
                "exec",
                "-T",
                "-u",
                "postgres",
                "postgres",
                "psql",
                "-X",
                "-At",
                "-d",
                "postgres",
                "-c",
                "SELECT current_setting('max_connections'), current_setting('shared_buffers'), "
                "current_setting('password_encryption'), current_setting('fsync'), "
                "current_setting('full_page_writes'), current_setting('autovacuum')",
                capture=True,
            )
            assert settings == "50|256MB|scram-sha-256|on|on|on", settings
            role_flags = compose(
                "exec",
                "-T",
                "-u",
                "postgres",
                "postgres",
                "psql",
                "-X",
                "-At",
                "-d",
                "postgres",
                "-c",
                "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
                "FROM pg_roles WHERE rolname IN ('smc_runtime','smc_migration') ORDER BY rolname",
                capture=True,
            )
            assert role_flags == "smc_migration|f|f|f|f|f\nsmc_runtime|f|f|f|f|f", role_flags
            db_properties = compose(
                "exec",
                "-T",
                "-u",
                "postgres",
                "postgres",
                "psql",
                "-X",
                "-At",
                "-d",
                "smc_p76_test",
                "-c",
                "SELECT pg_encoding_to_char(encoding), current_setting('TimeZone') "
                "FROM pg_database WHERE datname = current_database()",
                capture=True,
            )
            assert db_properties == "UTF8|UTC", db_properties
            hba = compose(
                "exec",
                "-T",
                "-u",
                "postgres",
                "postgres",
                "psql",
                "-X",
                "-At",
                "-d",
                "postgres",
                "-c",
                "SELECT count(*) FROM pg_hba_file_rules WHERE auth_method = 'trust'",
                capture=True,
            )
            assert hba == "0", hba
            expect_failure(
                *base,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "dbtools",
                "sh",
                "-c",
                "PGPASSWORD=invalid-p76-only psql -X -At -d smc_p76_test -c 'SELECT 1'",
                env=env,
                reason="password authentication failed",
            )
            print("PASS resource, durability, authentication and role policy", flush=True)

            def client(mode: str, *args: str) -> str:
                return compose(
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--no-deps",
                    "-e",
                    f"P76_PROBE_MODE={mode}",
                    "-e",
                    f"P76_MIGRATE={'1' if mode in {'seed', 'prepare', 'cleanup'} else ''}",
                    "db-client",
                    "uv",
                    "run",
                    "--no-sync",
                    "python",
                    "scripts/p7_6_db_exec.py",
                    "migration" if mode in {"seed", "prepare", "cleanup"} else "runtime",
                    *args,
                    capture=True,
                )

            def alembic(*args: str) -> str:
                return compose(
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--no-deps",
                    "db-client",
                    "uv",
                    "run",
                    "--no-sync",
                    "python",
                    "scripts/p7_6_db_exec.py",
                    "migration",
                    "uv",
                    "run",
                    "--no-sync",
                    "alembic",
                    *args,
                    capture=True,
                )

            def bootstrap(database: str) -> None:
                # docker exec inherits the Compose environment, not the root-stage
                # entrypoint's exported tmpfs paths. On Linux the owner-only host
                # mounts are unreadable to postgres, so use the staged copies.
                compose(
                    "exec",
                    "-T",
                    "-u",
                    "postgres",
                    "-e",
                    f"SMC_POSTGRES_DB={database}",
                    "-e",
                    "SMC_DB_RUNTIME_PASSWORD_FILE=/run/postgres-secrets/runtime_password",
                    "-e",
                    "SMC_DB_MIGRATION_PASSWORD_FILE=/run/postgres-secrets/migration_password",
                    "postgres",
                    "sh",
                    "/docker-entrypoint-initdb.d/010-bootstrap.sh",
                )

            alembic("upgrade", "head")
            require_expected_database_current(alembic("current"))
            assert "No new upgrade operations detected" in alembic("check")
            bootstrap("smc_p76_test")
            require_expected_database_current(alembic("current"))
            assert "PASS prepare" in client("prepare", "python", "scripts/p7_6_db_probe.py")
            assert "PASS role" in client("role", "python", "scripts/p7_6_db_probe.py")
            assert "PASS pool" in client("pool", "python", "scripts/p7_6_db_probe.py")
            assert "PASS capacity" in client("capacity", "python", "scripts/p7_6_db_probe.py")
            assert "PASS cleanup" in client("cleanup", "python", "scripts/p7_6_db_probe.py")
            print("PASS fresh migration, Alembic drift, least privilege and pool bound", flush=True)

            # A second synthetic DB tests the predecessor-to-head path without fixture data.
            bootstrap("smc_p76_upgrade_test")
            env["SMC_POSTGRES_DB"] = "smc_p76_upgrade_test"
            expect_failure(
                *base,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "db-client",
                "uv",
                "run",
                "--no-sync",
                "python",
                "scripts/p7_6_db_exec.py",
                "runtime",
                "uv",
                "run",
                "--no-sync",
                "alembic",
                "upgrade",
                "head",
                env=env,
                reason="permission denied",
            )
            alembic("upgrade", "20261002_0039")
            client("seed", "python", "scripts/p7_6_db_probe.py")
            alembic("upgrade", "head")
            assert "PASS verify" in client("verify", "python", "scripts/p7_6_db_probe.py")
            print("PASS previous-head upgrade preserves synthetic data", flush=True)

            env["SMC_POSTGRES_DB"] = "smc_p76_test"
            client("seed", "python", "scripts/p7_6_db_probe.py")
            artifact = compose(
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "dbtools",
                "sh",
                "/opt/postgres/backup.sh",
                capture=True,
            ).splitlines()[-1]
            dump = backup / Path(artifact).name
            assert dump.is_file() and dump.stat().st_size > 1024
            assert dump.stat().st_mode & 0o777 == 0o600
            assert all(Path(path).read_text() not in dump.name for path in files.values())
            bootstrap("smc_p76_restore_test")
            env["SMC_POSTGRES_DB"] = "smc_p76_restore_test"
            compose(
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "-e",
                f"SMC_DB_RESTORE_FILE={dump.name}",
                "dbtools",
                "sh",
                "/opt/postgres/restore-smoke.sh",
            )
            require_expected_database_current(alembic("current"))
            assert "PASS verify" in client("verify", "python", "scripts/p7_6_db_probe.py")
            print("PASS backup, isolated restore, schema and data", flush=True)

            sizes = compose(
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "dbtools",
                "sh",
                "-c",
                'export PGPASSWORD=$(cat "$SMC_DB_MIGRATION_PASSWORD_FILE"); '
                'psql -X -A -d "$SMC_POSTGRES_DB" -f /opt/postgres/size.sql',
                capture=True,
            )
            assert "database_bytes" in sizes and "total_bytes" in sizes
            print("PASS aggregate-only storage-size view", flush=True)

            compose("up", "-d", "--force-recreate", "postgres")
            assert "PASS verify" in client("verify", "python", "scripts/p7_6_db_probe.py")
            print("PASS named-volume persistence after container recreation", flush=True)

            instance = compose(
                "--profile",
                "verify",
                "run",
                "-d",
                "--no-deps",
                "-e",
                "P76_PROBE_MODE=restart",
                "db-client",
                "uv",
                "run",
                "--no-sync",
                "python",
                "scripts/p7_6_db_exec.py",
                "runtime",
                "python",
                "scripts/p7_6_db_probe.py",
                capture=True,
            ).splitlines()[-1]
            try:
                deadline = time.monotonic() + 20
                while "READY" not in run("docker", "logs", instance, env=env, capture=True):
                    if time.monotonic() > deadline:
                        raise TimeoutError("restart probe did not become ready")
                    time.sleep(0.25)
                compose("restart", "postgres")
                compose("up", "-d", "--wait", "postgres")
                marker = "/tmp/p76-postgres-restarted"  # noqa: S108 - disposable test container
                run("docker", "exec", instance, "touch", marker, env=env)
                assert run("docker", "wait", instance, env=env, capture=True) == "0"
                assert "RECOVERED" in run("docker", "logs", instance, env=env, capture=True)
            finally:
                run("docker", "rm", "-f", instance, env=env)
            print("PASS pooled backend reconnect after PostgreSQL restart", flush=True)
        finally:
            compose("down", "-v", "--remove-orphans")
            print(f"Removed isolated Compose project {project}", flush=True)


if __name__ == "__main__":
    main()
