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
    ["p7_6_postgres_smoke.py", "infra2b_cloud_restore_drill.py"],
)
def test_restore_and_foundation_smokes_track_the_repository_alembic_head(
    operator_script: str,
) -> None:
    backend_root = Path(__file__).resolve().parents[2]
    target, _scripts = alembic_graph(backend_root)
    smoke = run_path(str(backend_root.parent / "scripts" / operator_script))
    assert smoke["CURRENT_REVISION"] == target


def test_p7_13_backup_restore_compose_tracks_the_repository_alembic_head() -> None:
    backend_root = Path(__file__).resolve().parents[2]
    target, _scripts = alembic_graph(backend_root)
    smoke = run_path(str(backend_root.parent / "scripts" / "p7_13_backup_restore_smoke.py"))

    assert smoke["_validated_current_revision"]() == target
