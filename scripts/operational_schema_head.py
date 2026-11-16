"""Authoritative release-schema declaration for isolated operational tooling."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from pathlib import Path

EXPECTED_RELEASE_SCHEMA_HEAD = "20261116_0079"
_REVISION_LINE = re.compile(r"(?P<revision>[A-Za-z0-9][A-Za-z0-9_.-]*)(?:\s+\(head\))?")


def _literal_assignment(module: ast.Module, name: str, *, path: Path) -> str | None:
    values: list[ast.expr | None] = []
    for node in module.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == name:
                values.append(node.value)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            values.append(node.value)
    if len(values) != 1:
        raise RuntimeError(f"Alembic migration {path.name} must declare one {name}")
    value = values[0]
    if not isinstance(value, ast.Constant) or not isinstance(
        value.value, (str, type(None))
    ):
        raise TypeError(
            f"Alembic migration {path.name} has an unsupported {name} declaration"
        )
    return value.value


def repository_alembic_heads(backend_root: Path) -> tuple[str, ...]:
    """Read revision metadata independently from the repository migration source."""

    revisions: dict[str, str | None] = {}
    for path in sorted((backend_root / "alembic" / "versions").glob("*.py")):
        module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        revision = _literal_assignment(module, "revision", path=path)
        down_revision = _literal_assignment(module, "down_revision", path=path)
        if revision is None:
            raise RuntimeError(
                f"Alembic migration {path.name} has no revision identifier"
            )
        if revision in revisions:
            raise RuntimeError(f"duplicate Alembic revision {revision}")
        revisions[revision] = down_revision
    if not revisions:
        return ()
    for revision, parent in revisions.items():
        if parent is not None and parent not in revisions:
            raise RuntimeError(
                f"Alembic revision {revision} references missing parent revision {parent}"
            )
    for revision in revisions:
        visited: set[str] = set()
        current: str | None = revision
        while current is not None:
            if current in visited:
                raise RuntimeError(
                    f"Alembic migration graph contains a cycle at {current}"
                )
            visited.add(current)
            current = revisions[current]
    return tuple(
        sorted(set(revisions) - {value for value in revisions.values() if value})
    )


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

    revisions: list[str] = []
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = _REVISION_LINE.fullmatch(stripped)
        if match is None:
            raise RuntimeError(
                "operational database current output contains an unsupported revision line; "
                f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={stripped}"
            )
        revisions.append(match.group("revision"))
    return require_expected_database_revisions(revisions)


def require_expected_database_revisions(revisions: Iterable[str]) -> str:
    """Require the complete ``alembic_version`` row set to be the declared release head."""

    actual_revisions = tuple(revisions)
    if len(actual_revisions) != 1:
        actual = ", ".join(actual_revisions) if actual_revisions else "none"
        raise RuntimeError(
            "operational schema contract requires exactly one database Alembic revision; "
            f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={actual}"
        )
    actual = actual_revisions[0]
    if actual != EXPECTED_RELEASE_SCHEMA_HEAD:
        raise RuntimeError(
            "operational database current revision does not match release schema head; "
            f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual={actual}"
        )
    return actual
