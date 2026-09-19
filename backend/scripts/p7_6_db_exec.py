"""Inject an encoded DB URL from mounted secret files before an offline DB command."""

import os
import re
import sys
from pathlib import Path

from sqlalchemy.engine import URL


def build_database_url(*, role: str, password: str, host: str, database: str) -> str:
    """Let SQLAlchemy encode reserved password characters; never hand-build URLs."""

    if role not in {"smc_runtime", "smc_migration"}:
        raise ValueError("Unsupported database role")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", database):
        raise ValueError("Invalid dedicated database name")
    return URL.create(
        "postgresql+psycopg",
        username=role,
        password=password,
        host=host,
        port=5432,
        database=database,
    ).render_as_string(hide_password=False)


def main() -> None:
    """Run as runtime or migration role without placing a credential in argv."""

    if len(sys.argv) < 3 or sys.argv[1] not in {"runtime", "migration"}:
        raise SystemExit("Usage: p7_6_db_exec.py runtime|migration command [args...]")
    database_name = os.environ.get("SMC_POSTGRES_DB", "")
    if (
        os.environ.get("SMC_ENVIRONMENT") != "test"
        or not database_name.startswith("smc_p76_")
        or not database_name.endswith("_test")
    ):
        raise SystemExit("P7.6 DB URL compatibility wrapper is restricted to isolated test DBs")
    database = os.environ["SMC_POSTGRES_DB"]
    host = os.environ["SMC_DB_HOST"]
    runtime_password = Path(os.environ["SMC_DB_RUNTIME_PASSWORD_FILE"]).read_text()
    runtime_password = runtime_password.rstrip("\n")
    os.environ["SMC_DATABASE_URL"] = build_database_url(
        role="smc_runtime", password=runtime_password, host=host, database=database
    )
    if sys.argv[1] == "migration":
        migration_password = (
            Path(os.environ["SMC_DB_MIGRATION_PASSWORD_FILE"]).read_text().rstrip("\n")
        )
        os.environ["SMC_DATABASE_MIGRATION_URL"] = build_database_url(
            role="smc_migration", password=migration_password, host=host, database=database
        )
    os.execvp(sys.argv[2], sys.argv[2:])  # noqa: S606 - replace wrapper, never print URLs


if __name__ == "__main__":
    main()
