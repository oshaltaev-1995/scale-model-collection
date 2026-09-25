"""Read-only P7.14 migration/deployment preflight CLI."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from scale_model_collection.deploy_safety import (
    DeploySafetyError,
    alembic_graph,
    audit_migrations,
    migration_path,
    preflight,
    read_backup_evidence,
    resolve_release,
)


def _write_protected(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, help="local Git commit SHA")
    parser.add_argument("--current-revision", required=True)
    parser.add_argument("--backup-status", required=True, type=Path)
    parser.add_argument("--strict-production", action="store_true")
    parser.add_argument("--approve-irreversible", action="store_true")
    parser.add_argument("--restore-plan")
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    backend_root = Path(__file__).resolve().parents[2]
    repo_root = backend_root.parent
    try:
        release = resolve_release(repo_root, arguments.release)
        target, scripts = alembic_graph(backend_root)
        paths = migration_path(
            scripts,
            current_revision=arguments.current_revision,
            target_revision=target,
        )
        reviews = audit_migrations(paths)
        result = preflight(
            release=release,
            current_revision=arguments.current_revision,
            target_revision=target,
            reviews=reviews,
            backup=read_backup_evidence(arguments.backup_status),
            strict_production=arguments.strict_production,
            approve_irreversible=arguments.approve_irreversible,
            restore_plan=arguments.restore_plan,
        )
        payload = result.json() | {"migrations": [review.json() for review in reviews]}
        rendered = json.dumps(payload, indent=2, sort_keys=True) + "\n"
        if arguments.output:
            _write_protected(arguments.output, rendered)
        print(rendered, end="")
    except DeploySafetyError as exc:
        print(f"deployment preflight failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
