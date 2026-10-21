"""Keep the isolated P7.13 restore contract on the repository Alembic head."""

import re
from pathlib import Path

from scale_model_collection.deploy_safety import alembic_graph


def test_backup_restore_smoke_tracks_the_repository_alembic_head() -> None:
    backend_root = Path(__file__).resolve().parents[2]
    repository_root = backend_root.parent
    target, _scripts = alembic_graph(backend_root)
    compose = (repository_root / "compose.backup-test.yaml").read_text(encoding="utf-8")

    anchor = re.search(r'x-current-alembic-revision: &current-alembic-revision "([^"]+)"', compose)
    restore_default = re.search(r"P713_EXPECTED_ALEMBIC_REVISION:-([^}]+)", compose)

    assert anchor is not None
    assert restore_default is not None
    assert anchor.group(1) == target
    assert restore_default.group(1) == target
