from __future__ import annotations

import runpy
from collections.abc import Callable
from pathlib import Path

import pytest


def _contract() -> Callable[..., str]:
    repository_root = Path(__file__).resolve().parents[3]
    namespace = runpy.run_path(str(repository_root / "scripts/infra2b_restore_contract.py"))
    return namespace["require_restored_revision"]


def test_restored_revision_binds_declared_metadata_and_database_row() -> None:
    require_restored_revision = _contract()

    assert (
        require_restored_revision(
            expected_source_revision="20261108_0077",
            backup_metadata_revision="20261108_0077",
            database_revisions=("20261108_0077",),
        )
        == "20261108_0077"
    )


@pytest.mark.parametrize(
    ("expected", "metadata", "database"),
    [
        ("20261103_0076", "20261108_0077", ("20261108_0077",)),
        ("20261108_0077", "20261108_0077", ("20261103_0076",)),
        ("20261108_0077", "20261108_0077", ()),
        ("20261108_0077", "20261108_0077", ("20261108_0077", "branch_head")),
    ],
)
def test_restored_revision_rejects_any_contradiction(
    expected: str,
    metadata: str,
    database: tuple[str, ...],
) -> None:
    require_restored_revision = _contract()

    with pytest.raises(RuntimeError):
        require_restored_revision(
            expected_source_revision=expected,
            backup_metadata_revision=metadata,
            database_revisions=database,
        )
