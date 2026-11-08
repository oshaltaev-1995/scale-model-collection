"""Authoritative release-schema declaration for isolated operational tooling."""

from __future__ import annotations

import ast
import re
from pathlib import Path

EXPECTED_RELEASE_SCHEMA_HEAD = "20261108_0077"
_REVISION_LINE = re.compile(r"(?P<revision>[0-9]{8}_[0-9]{4})(?:\s+\(head\))?")


def repository_alembic_heads(backend_root: Path) -> tuple[str, ...]:
    """Read revision metadata independently from the repository migration source."""

    revisions: dict[str, str | None] = {}
    for path in sorted((backend_root / "alembic" / "versions").glob("*.py")):
        revision: str | None = None
        down_revision: str | None = None
        for node in ast.parse(path.read_text(encoding="utf-8"), filename=str(path)).body:
            name: str | None = None
            value: ast.expr | None = None
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name, value = node.target.id, node.value
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name):
                    name, value = target.id, node.value
            if name == "revision" and isinstance(value, ast.Constant):
                revision = value.value if isinstance(value.value, str) else None
            elif name == "down_revision" and isinstance(value, ast.Constant):
                down_revision = value.value if isinstance(value.value, str) else None
        if revision is not None:
            revisions[revision] = down_revision
    return tuple(sorted(set(revisions) - {value for value in revisions.values() if value}))


def require_expected_repository_head(backend_root: Path) -> str:
    """Fail closed unless the migration graph has the declared single release head."""

    heads = repository_alembic_heads(backend_root)
    if len(heads) != 1:
        actual = ", ".join(heads) if heads else "none"
        raise RuntimeError(
            "operational schema contract requires exactly one repository Alembic head; "
            f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={actual}"
        )
    actual = heads[0]
    if actual != EXPECTED_RELEASE_SCHEMA_HEAD:
        raise RuntimeError(
            "operational schema contract does not match repository Alembic head; "
            f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={actual}"
        )
    return actual


def require_expected_database_current(output: str) -> str:
    """Validate the exact database revision reported by ``alembic current``."""

    revisions = tuple(
        match.group("revision")
        for line in output.splitlines()
        if (match := _REVISION_LINE.fullmatch(line.strip())) is not None
    )
    if revisions != (EXPECTED_RELEASE_SCHEMA_HEAD,):
        actual = ", ".join(revisions) if revisions else "none"
        raise RuntimeError(
            "operational database current revision does not match release schema head; "
            f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={actual}"
        )
    return revisions[0]
