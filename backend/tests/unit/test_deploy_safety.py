from datetime import UTC, datetime, timedelta
from pathlib import Path
from runpy import run_path

import pytest

from scale_model_collection.deploy_safety import (
    BackupEvidence,
    DeploymentLock,
    DeploymentRun,
    DeployPhase,
    DeploySafetyError,
    MigrationRisk,
    alembic_graph,
    classify_migration_source,
    migration_path,
    preflight,
    read_backup_evidence,
    validate_backup,
)

EXPECTED_RELEASE_SCHEMA_HEAD = run_path(
    str(Path(__file__).resolve().parents[3] / "scripts" / "operational_schema_head.py")
)["EXPECTED_RELEASE_SCHEMA_HEAD"]


def evidence(*, age: timedelta = timedelta(minutes=5), independent: bool = False) -> BackupEvidence:
    return BackupEvidence(
        status="verified",
        created_at=datetime.now(UTC) - age,
        within_rpo=True,
        verified=True,
        independent=independent,
    )


def test_additive_and_destructive_migration_classification() -> None:
    additive = classify_migration_source(
        'revision = "new"\ndef upgrade():\n    op.add_column("items", sa.Column("x"))\n'
    )
    destructive = classify_migration_source(
        'revision = "bad"\ndef upgrade():\n    op.drop_column("items", "private_data")\n'
    )
    assert additive.risk == MigrationRisk.REVERSIBLE
    assert destructive.risk == MigrationRisk.IRREVERSIBLE
    assert destructive.review_flags == ("destructive:drop_column",)


def test_raw_sql_and_non_null_require_review() -> None:
    review = classify_migration_source(
        "def upgrade():\n"
        "    op.execute('UPDATE items SET x = 1')\n"
        "    op.alter_column('items', 'x', nullable=False)\n"
    )
    assert review.risk == MigrationRisk.CONDITIONALLY_REVERSIBLE
    assert set(review.review_flags) == {
        "manual_review:alter_column",
        "manual_review:execute",
        "non_null_transition",
        "raw_sql",
    }


def test_backup_policy_is_fresh_for_migration_and_independent_in_strict_mode() -> None:
    assert validate_backup(evidence(), migration_count=1, strict_production=False).endswith(
        "simulation"
    )
    with pytest.raises(DeploySafetyError, match="stale"):
        validate_backup(
            evidence(age=timedelta(hours=2)), migration_count=1, strict_production=False
        )
    with pytest.raises(DeploySafetyError, match="independent"):
        validate_backup(evidence(), migration_count=0, strict_production=True)


def test_irreversible_preflight_requires_approval_and_restore_plan() -> None:
    review = classify_migration_source("def upgrade():\n    op.drop_table('users')\n")
    with pytest.raises(DeploySafetyError, match="explicit approval"):
        preflight(
            release="a" * 40,
            current_revision="old",
            target_revision="new",
            reviews=[review],
            backup=evidence(),
            strict_production=False,
        )
    result = preflight(
        release="a" * 40,
        current_revision="old",
        target_revision="new",
        reviews=[review],
        backup=evidence(),
        strict_production=False,
        approve_irreversible=True,
        restore_plan="verified-backup-id",
    )
    assert result.rollback_class == "restore_required_if_incompatible"


def test_deployment_sequence_requires_every_gate() -> None:
    run = DeploymentRun(require_drain=True, require_worker=True)
    for phase in (
        DeployPhase.PRECHECK,
        DeployPhase.BACKUP,
        DeployPhase.DRAIN,
        DeployPhase.MIGRATE,
        DeployPhase.START,
        DeployPhase.READINESS,
        DeployPhase.WORKER,
        DeployPhase.SMOKE,
        DeployPhase.COMMITTED,
    ):
        run.complete(phase)
    assert run.phase == DeployPhase.COMMITTED


def test_health_or_smoke_failure_cannot_commit() -> None:
    run = DeploymentRun(require_drain=False, require_worker=False)
    run.complete(DeployPhase.PRECHECK)
    run.complete(DeployPhase.BACKUP)
    run.complete(DeployPhase.MIGRATE)
    run.complete(DeployPhase.START)
    run.fail()
    with pytest.raises(DeploySafetyError, match="cannot advance"):
        run.complete(DeployPhase.COMMITTED)


@pytest.mark.parametrize(
    "failure_phase",
    [DeployPhase.READINESS, DeployPhase.WORKER, DeployPhase.SMOKE],
)
def test_each_post_start_gate_blocks_success(failure_phase: DeployPhase) -> None:
    run = DeploymentRun(require_drain=False, require_worker=True)
    for phase in (DeployPhase.PRECHECK, DeployPhase.BACKUP, DeployPhase.MIGRATE, DeployPhase.START):
        run.complete(phase)
    for phase in (DeployPhase.READINESS, DeployPhase.WORKER, DeployPhase.SMOKE):
        if phase == failure_phase:
            run.fail()
            break
        run.complete(phase)
    with pytest.raises(DeploySafetyError, match="cannot advance"):
        run.complete(DeployPhase.COMMITTED)


def test_deployment_lock_rejects_concurrent_process(tmp_path: Path) -> None:
    lock_path = tmp_path / "deploy.lock"
    with DeploymentLock(lock_path):
        with pytest.raises(DeploySafetyError, match="another deployment"):
            with DeploymentLock(lock_path):
                pass


def test_actual_previous_head_path_and_unknown_revision_fail_closed() -> None:
    backend_root = Path(__file__).resolve().parents[2]
    target, scripts = alembic_graph(backend_root)
    assert target == EXPECTED_RELEASE_SCHEMA_HEAD
    paths = migration_path(scripts, current_revision="20261004_0041", target_revision=target)
    assert [path.name for path in paths] == [
        "20261005_0042_direct_messaging_persistence.py",
        "20261005_0043_messaging_abuse_moderation.py",
        "20261005_0044_exchange_offers.py",
        "20261006_0045_direct_message_exchange_context.py",
        "20261006_0046_data_privacy_closure.py",
        "20261009_0047_community_posts.py",
        "20261010_0048_community_interactions.py",
        "20261010_0049_community_interest_graph.py",
        "20261010_0050_community_recommendation_feedback.py",
        "20261010_0051_community_trust_safety.py",
        "20261016_0052_closed_alpha_access.py",
        "20261017_0053_legal_acceptance.py",
        "20261020_0054_catalogue_review_workflow.py",
        "20261021_0055_catalogue_authoring.py",
        "20261021_0056_catalogue_wishlist_progress.py",
        "20261021_0057_catalogue_media_manufacturer_scope.py",
        "20261021_0058_catalogue_logos.py",
        "20261021_0059_catalogue_logo_own_artwork.py",
        "20261022_0060_catalogue_placeholders.py",
        "20261023_0061_portable_restore.py",
        "20261027_0062_catalogue_item_media_publication.py",
        "20261028_0063_catalogue_media_quick_publish.py",
        "20261028_0064_catalogue_media_batch_publication.py",
        "20261028_0065_catalogue_logo_operations.py",
        "20261029_0066_audit_resource_timeline_index.py",
        "20261029_0067_catalogue_media_audit_order_index.py",
        "20261030_0068_collection_item_issue_number.py",
        "20261030_0069_collection_item_deletion_generation.py",
        "20261031_0070_public_profile_directory.py",
        "20261031_0071_incoming_message_policy.py",
        "20261101_0072_add_r7_controlled_media_recovery_.py",
        "20261102_0073_r7_candidate_registration_execution.py",
        "20261103_0074_r7_rights_provenance_qa.py",
        "20261103_0075_r7e1_attribution_qa_closeout.py",
        "20261103_0076_r7g_recovery_targets.py",
        "20261108_0077_r7h1_packet_evidence_modes.py",
        "20261111_0078_catalogue_item_logical_removal.py",
        "20261116_0079_catalogue_prototype_years.py",
        "20261117_0080_public_showcase_photos.py",
        "20261209_0081_catalogue_logo_locales.py",
        "20261209_0082_catalogue_execution_colours.py",
        "20261210_0083_catalogue_factory_navigation.py",
        "20261211_0084_account_self_service.py",
        "20261213_0085_catalogue_logo_clear.py",
        "20261213_0086_catalogue_logo_activation_clear_snapshot.py",
        "20261221_0087_collection_catalogue_selection.py",
        "20261222_0088_site_admin.py",
        "20261223_0089_review_authority.py",
        "20261224_0090_exchange_presentation.py",
        "20261226_0091_contact_request.py",
        "20261226_0092_subjects_appeals.py",
        "20261226_0093_review_reasons.py",
        "20261226_0094_private_message_files.py",
        "20261226_0095_admin_moderation.py",
        "20261229_0096_photo_replacement.py",
        "20261229_0097_create_request_receipts.py",
        "20261230_0098_private_photo_frame.py",
        "20261230_0099_restriction_reviews.py",
        "20261230_0100_r7_catalogue_renderer.py",
        "20270102_0101_r7_pillow_13_1.py",
    ]
    with pytest.raises(DeploySafetyError, match="unknown"):
        migration_path(scripts, current_revision="unknown_revision", target_revision=target)


def test_multiple_repository_heads_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    class BranchedScripts:
        @staticmethod
        def get_heads() -> list[str]:
            return ["branch_a", "branch_b"]

    monkeypatch.setattr(
        "scale_model_collection.deploy_safety.ScriptDirectory.from_config",
        lambda _configuration: BranchedScripts(),
    )
    with pytest.raises(DeploySafetyError, match="exactly one Alembic head"):
        alembic_graph(Path(__file__).resolve().parents[2])


def test_expand_then_contract_requires_separate_destructive_approval() -> None:
    expand = classify_migration_source(
        "def upgrade():\n    op.add_column('items', sa.Column('replacement'))\n"
    )
    contract = classify_migration_source("def upgrade():\n    op.drop_column('items', 'legacy')\n")
    assert expand.risk == MigrationRisk.REVERSIBLE
    assert contract.risk == MigrationRisk.IRREVERSIBLE
    with pytest.raises(DeploySafetyError, match="explicit approval"):
        preflight(
            release="a" * 40,
            current_revision="expanded",
            target_revision="contracted",
            reviews=[contract],
            backup=evidence(),
            strict_production=False,
        )


def test_code_only_preflight_uses_previous_release_rollback() -> None:
    result = preflight(
        release="a" * 40,
        current_revision="head",
        target_revision="head",
        reviews=[],
        backup=evidence(),
        strict_production=False,
    )
    assert result.migration_count == 0
    assert result.rollback_class == "previous_code_release"


def test_reads_the_p7_13_verified_at_status_contract(tmp_path: Path) -> None:
    status = tmp_path / "latest.json"
    status.write_text(
        '{"status":"verified","verified_at":"2026-09-25T10:00:00+00:00","within_rpo":true}',
        encoding="utf-8",
    )
    result = read_backup_evidence(status)
    assert result.verified is True
    assert result.independent is False
