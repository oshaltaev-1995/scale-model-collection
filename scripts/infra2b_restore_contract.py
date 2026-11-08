"""Shared fail-closed revision checks for production and isolated INFRA-2B restores."""

from __future__ import annotations

import re
from collections.abc import Iterable

_REVISION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def require_restored_revision(
    *,
    expected_source_revision: str,
    backup_metadata_revision: object,
    database_revisions: Iterable[str],
) -> str:
    """Bind declared source, immutable backup metadata and restored DB rows before migration."""

    if _REVISION.fullmatch(expected_source_revision) is None:
        raise RuntimeError("INFRA-2B expected source revision is invalid")
    if backup_metadata_revision != expected_source_revision:
        raise RuntimeError(
            "INFRA-2B backup metadata revision does not match the declared source revision; "
            f"expected={expected_source_revision} actual={backup_metadata_revision}"
        )
    actual = tuple(database_revisions)
    if len(actual) != 1:
        rendered = ", ".join(actual) if actual else "none"
        raise RuntimeError(
            "INFRA-2B restored database must contain exactly one Alembic revision; "
            f"expected={expected_source_revision} actual={rendered}"
        )
    if actual[0] != expected_source_revision:
        raise RuntimeError(
            "INFRA-2B restored database revision does not match backup metadata; "
            f"expected={expected_source_revision} actual={actual[0]}"
        )
    return actual[0]
