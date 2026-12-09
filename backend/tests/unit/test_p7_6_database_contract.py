"""P7.6 connection identity and bounded-pool policy checks."""

from pathlib import Path
from runpy import run_path

import pytest
from pydantic import ValidationError
from scripts.p7_6_db_exec import build_database_url
from sqlalchemy.engine import make_url
from tests.unit.test_config import deployed_settings

from scale_model_collection.deploy_safety import alembic_graph
from scale_model_collection.secret_files import deployed_database_url

_OPERATIONAL_SCHEMA = run_path(
    str(Path(__file__).resolve().parents[3] / "scripts" / "operational_schema_head.py")
)
EXPECTED_RELEASE_SCHEMA_HEAD = _OPERATIONAL_SCHEMA["EXPECTED_RELEASE_SCHEMA_HEAD"]
repository_alembic_heads = _OPERATIONAL_SCHEMA["repository_alembic_heads"]
require_expected_repository_head = _OPERATIONAL_SCHEMA["require_expected_repository_head"]
require_expected_database_current = _OPERATIONAL_SCHEMA["require_expected_database_current"]


def test_special_character_password_round_trips_without_hand_built_url() -> None:
    password = "synthetic:@/%+?password"
    url = build_database_url(
        role="smc_runtime", password=password, host="postgres", database="smc_p76_test"
    )
    parsed = make_url(url)

    assert parsed.password == password
    assert parsed.username == "smc_runtime"
    assert parsed.database == "smc_p76_test"
    assert password not in url


@pytest.mark.parametrize("role", ["postgres", "smc_migration"])
def test_deployed_runtime_rejects_admin_or_migration_role(role: str) -> None:
    if role == "postgres":
        with pytest.raises(ValueError, match="role"):
            deployed_database_url(
                host="db.internal.invalid", database="collector", role=role, password="synthetic"
            )
    else:
        migration = deployed_database_url(
            host="db.internal.invalid", database="collector", role=role, password="synthetic"
        )
        assert make_url(migration).username == "smc_migration"
    assert make_url(deployed_settings().database_url.get_secret_value()).username == "smc_runtime"


def test_pool_settings_are_bounded_and_default_to_process_policy() -> None:
    settings = deployed_settings()
    assert settings.db_pool_size is None
    assert settings.db_max_overflow is None
    assert settings.db_pool_timeout_seconds == 5

    with pytest.raises(ValidationError):
        deployed_settings(db_pool_size=100)
    with pytest.raises(ValidationError):
        deployed_settings(db_max_overflow=100)
    with pytest.raises(ValidationError):
        deployed_settings(db_pool_timeout_seconds=0)
    with pytest.raises(ValidationError, match="process connection budget"):
        deployed_settings(db_pool_size=10, db_max_overflow=10)
    with pytest.raises(ValidationError, match="process connection budget"):
        deployed_settings(process_role="worker", db_pool_size=5, db_max_overflow=5)


def test_url_builder_rejects_unapproved_role_and_database_name() -> None:
    with pytest.raises(ValueError, match="role"):
        build_database_url(
            role="postgres", password="synthetic", host="postgres", database="smc_p76_test"
        )
    with pytest.raises(ValueError, match="database name"):
        build_database_url(
            role="smc_runtime", password="synthetic", host="postgres", database="bad-name"
        )


@pytest.mark.parametrize(
    "operator_script",
    [
        "p7_6_postgres_smoke.py",
        "p7_13_backup_restore_smoke.py",
        "infra2b_cloud_restore_drill.py",
    ],
)
def test_restore_and_foundation_smokes_track_the_repository_alembic_head(
    operator_script: str,
) -> None:
    backend_root = Path(__file__).resolve().parents[2]
    target, _scripts = alembic_graph(backend_root)
    smoke = run_path(str(backend_root.parent / "scripts" / operator_script))
    assert smoke["CURRENT_REVISION"] == target == EXPECTED_RELEASE_SCHEMA_HEAD


def _revision(path: Path, *, revision: str, down_revision: str | None) -> None:
    path.write_text(
        f"revision = {revision!r}\ndown_revision = {down_revision!r}\n",
        encoding="utf-8",
    )


def test_operational_schema_head_rejects_stale_missing_and_multiple_heads(tmp_path: Path) -> None:
    backend_root = tmp_path / "backend"
    versions = backend_root / "alembic" / "versions"
    versions.mkdir(parents=True)
    _revision(versions / "0076.py", revision="20261103_0076", down_revision=None)

    assert repository_alembic_heads(backend_root) == ("20261103_0076",)
    with pytest.raises(
        RuntimeError, match=f"expected={EXPECTED_RELEASE_SCHEMA_HEAD} actual=20261103_0076"
    ):
        require_expected_repository_head(backend_root)

    _revision(
        versions / "0078.py",
        revision=EXPECTED_RELEASE_SCHEMA_HEAD,
        down_revision="20261103_0076",
    )
    assert require_expected_repository_head(backend_root) == EXPECTED_RELEASE_SCHEMA_HEAD

    _revision(versions / "branch.py", revision="branch_head", down_revision="20261103_0076")
    with pytest.raises(RuntimeError, match="exactly one repository Alembic head"):
        require_expected_repository_head(backend_root)


def test_operational_database_current_requires_exact_release_head() -> None:
    assert (
        require_expected_database_current(f"{EXPECTED_RELEASE_SCHEMA_HEAD} (head)\n")
        == EXPECTED_RELEASE_SCHEMA_HEAD
    )
    for stale in (
        "20261103_0076 (head)\n",
        f"20261103_0076\n{EXPECTED_RELEASE_SCHEMA_HEAD} (head)\n",
        "",
    ):
        with pytest.raises(RuntimeError, match=f"expected={EXPECTED_RELEASE_SCHEMA_HEAD}"):
            require_expected_database_current(stale)


def test_operational_database_current_rejects_an_additional_named_revision() -> None:
    with pytest.raises(RuntimeError, match="exactly one database Alembic revision"):
        require_expected_database_current(
            f"{EXPECTED_RELEASE_SCHEMA_HEAD} (head)\nbranch_head (head)\n"
        )


def test_operational_repository_head_rejects_a_missing_parent(tmp_path: Path) -> None:
    backend_root = tmp_path / "backend"
    versions = backend_root / "alembic" / "versions"
    versions.mkdir(parents=True)
    _revision(
        versions / "0078.py",
        revision=EXPECTED_RELEASE_SCHEMA_HEAD,
        down_revision="20261103_0076",
    )

    with pytest.raises(RuntimeError, match="missing parent revision 20261103_0076"):
        require_expected_repository_head(backend_root)


def test_backup_restore_compose_contract_matches_operational_head() -> None:
    script = run_path(
        str(Path(__file__).resolve().parents[3] / "scripts" / "p7_13_backup_restore_smoke.py")
    )
    assert script["_validated_current_revision"]() == EXPECTED_RELEASE_SCHEMA_HEAD
