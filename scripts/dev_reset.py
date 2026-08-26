#!/usr/bin/env python3
"""Explicit, guarded reset of manual local-development containers and volumes."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def read_local_environment(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args()
    if args.confirm != "delete-local-dev-data":
        raise SystemExit("Refusing reset: use --confirm delete-local-dev-data")

    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    if not env_path.exists():
        raise SystemExit("Refusing reset: .env does not exist")
    values = read_local_environment(env_path)
    if values.get("SMC_ENVIRONMENT") != "local":
        raise SystemExit("Refusing reset: SMC_ENVIRONMENT must be local")
    if values.get("SMC_POSTGRES_DB") != "smc_local":
        raise SystemExit("Refusing reset: SMC_POSTGRES_DB must be smc_local")
    if values.get("SMC_S3_BUCKET") != "smc-private-media":
        raise SystemExit("Refusing reset: SMC_S3_BUCKET must be smc-private-media")

    print("Deleting only the manual local PostgreSQL, Garage, and Mailpit volumes")
    subprocess.run(["docker", "compose", "down", "--volumes"], cwd=root, check=True)


if __name__ == "__main__":
    main()
