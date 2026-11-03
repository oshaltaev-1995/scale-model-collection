"""R7G exact compensation targets and authorizations.

Revision ID: 20261103_0076
Revises: 20261103_0075
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261103_0076"
down_revision: str | None = "20261103_0075"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _replace_state_transition_function(*, executing_can_cancel: bool) -> None:
    planned_targets = (
        "'executing', 'failed', 'cancelled'" if executing_can_cancel else "'executing', 'cancelled'"
    )
    compensation_targets = (
        "'completed', 'partial', 'failed', 'cancelled'"
        if executing_can_cancel
        else "'completed', 'partial', 'failed'"
    )
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION r7_state_transition_allowed(
            resource_table text,
            from_state text,
            to_state text
        ) RETURNS boolean AS $$
            SELECT CASE resource_table
                WHEN 'r7_media_recovery_jobs' THEN
                    (from_state = 'draft' AND to_state = 'ready')
                    OR (from_state = 'ready' AND to_state IN ('running', 'cancel_requested', 'failed'))
                    OR (from_state = 'running' AND to_state IN ('paused', 'cancel_requested', 'completed', 'failed'))
                    OR (from_state = 'paused' AND to_state IN ('running', 'cancel_requested', 'failed'))
                    OR (from_state = 'cancel_requested' AND to_state IN ('cancelled', 'failed'))
                WHEN 'r7_render_handoffs' THEN
                    (from_state = 'prepared' AND to_state IN ('dispatched', 'cancelled', 'failed'))
                    OR (from_state = 'dispatched' AND to_state IN ('acknowledged', 'result_received', 'cancelled', 'timed_out', 'failed'))
                    OR (from_state = 'acknowledged' AND to_state IN ('result_received', 'cancelled', 'timed_out', 'failed'))
                WHEN 'r7_render_attempts' THEN
                    (from_state = 'prepared' AND to_state IN ('handoff_pending', 'cancelled', 'failed'))
                    OR (from_state = 'handoff_pending' AND to_state IN ('rendering', 'cancelled', 'failed'))
                    OR (from_state = 'rendering' AND to_state IN ('result_received', 'cancelled', 'failed'))
                    OR (from_state = 'result_received' AND to_state IN ('qa_pending', 'rejected', 'failed'))
                    OR (from_state = 'qa_pending' AND to_state IN ('correction_required', 'completed', 'rejected', 'failed'))
                WHEN 'r7_external_result_receipts' THEN
                    (from_state = 'received' AND to_state IN ('quarantined', 'rejected', 'failed'))
                    OR (from_state = 'quarantined' AND to_state IN ('accepted_for_qa', 'rejected', 'failed'))
                WHEN 'r7_correction_requests' THEN
                    (from_state = 'open' AND to_state IN ('accepted', 'rejected', 'cancelled'))
                    OR (from_state = 'accepted' AND to_state IN ('consumed', 'cancelled'))
                WHEN 'r7_candidate_registration_operations' THEN
                    (from_state = 'prepared' AND to_state IN ('registering', 'cancelled', 'failed'))
                    OR (from_state = 'registering' AND to_state IN ('registered', 'failed', 'cleanup_required'))
                    OR (from_state = 'cleanup_required' AND to_state = 'failed')
                WHEN 'r7_cleanup_events' THEN
                    (from_state = 'planned' AND to_state IN ({planned_targets}))
                    OR (from_state = 'executing' AND to_state IN ({compensation_targets}))
                WHEN 'r7_rollback_events' THEN
                    (from_state = 'planned' AND to_state IN ({planned_targets}))
                    OR (from_state = 'executing' AND to_state IN ({compensation_targets}))
                ELSE false
            END
        $$ LANGUAGE sql IMMUTABLE STRICT
        """
    )


def upgrade() -> None:
    op.add_column("r7_cleanup_events", sa.Column("resumes_cleanup_event_id", sa.UUID()))
    op.create_foreign_key(
        "fk_r7_cleanup_resume",
        "r7_cleanup_events",
        "r7_cleanup_events",
        ["resumes_cleanup_event_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_r7_cleanup_resume", "r7_cleanup_events", ["resumes_cleanup_event_id"]
    )
    op.create_check_constraint(
        "ck_r7_cleanup_not_self_resume",
        "r7_cleanup_events",
        "resumes_cleanup_event_id IS NULL OR resumes_cleanup_event_id <> id",
    )

    op.add_column("r7_rollback_events", sa.Column("resumes_rollback_event_id", sa.UUID()))
    op.add_column("r7_rollback_events", sa.Column("target_count", sa.Integer()))
    op.create_foreign_key(
        "fk_r7_rollback_resume",
        "r7_rollback_events",
        "r7_rollback_events",
        ["resumes_rollback_event_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_r7_rollback_resume", "r7_rollback_events", ["resumes_rollback_event_id"]
    )
    op.create_check_constraint(
        "ck_r7_rollback_not_self_resume",
        "r7_rollback_events",
        "resumes_rollback_event_id IS NULL OR resumes_rollback_event_id <> id",
    )
    op.create_check_constraint(
        "ck_r7_rollback_target_count",
        "r7_rollback_events",
        "target_count IS NULL OR target_count BETWEEN 1 AND 500",
    )

    op.create_table(
        "r7_compensation_authorizations",
        sa.Column("cleanup_event_id", sa.UUID()),
        sa.Column("rollback_event_id", sa.UUID()),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("authorization_kind", sa.String(length=24), nullable=False),
        sa.Column("idempotency_key", sa.UUID(), nullable=False),
        sa.Column("manifest_version", sa.String(length=80), nullable=False),
        sa.Column("manifest_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("facts_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("authorization_reference", sa.String(length=200), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("created_by_actor_id", sa.UUID(), nullable=False),
        sa.Column("audit_correlation_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_r7_comp_auth_schema_version"),
        sa.CheckConstraint(
            "(cleanup_event_id IS NOT NULL)::int + (rollback_event_id IS NOT NULL)::int = 1",
            name="ck_r7_comp_auth_exact_event",
        ),
        sa.CheckConstraint(
            "authorization_kind IN ('execute', 'cancel', 'resume', 'extended_attempt')",
            name="ck_r7_comp_auth_kind",
        ),
        sa.CheckConstraint(
            "char_length(btrim(manifest_version)) > 0",
            name="ck_r7_comp_auth_manifest_version",
        ),
        sa.CheckConstraint(
            "char_length(btrim(authorization_reference)) > 0",
            name="ck_r7_comp_auth_reference",
        ),
        sa.CheckConstraint(
            "octet_length(manifest_fingerprint) = 32",
            name="ck_manifest_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(facts_fingerprint) = 32",
            name="ck_facts_fingerprint_sha256",
        ),
        sa.ForeignKeyConstraint(
            ["cleanup_event_id"], ["r7_cleanup_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rollback_event_id"], ["r7_rollback_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["created_by_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_r7_compensation_authorization_idempotency"),
    )
    op.create_index(
        "ix_r7_comp_auth_cleanup_created",
        "r7_compensation_authorizations",
        ["cleanup_event_id", "created_at"],
    )
    op.create_index(
        "ix_r7_comp_auth_rollback_created",
        "r7_compensation_authorizations",
        ["rollback_event_id", "created_at"],
    )

    op.create_table(
        "r7_compensation_targets",
        sa.Column("cleanup_event_id", sa.UUID()),
        sa.Column("rollback_event_id", sa.UUID()),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("candidate_registration_id", sa.UUID(), nullable=False),
        sa.Column("catalogue_media_id", sa.UUID()),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("target_kind", sa.String(length=32), nullable=False),
        sa.Column("protected_object_reference", sa.String(length=500), nullable=False),
        sa.Column("expected_checksum", sa.LargeBinary(length=32), nullable=False),
        sa.Column("expected_byte_size", sa.BigInteger(), nullable=False),
        sa.Column("expected_media_type", sa.String(length=100), nullable=False),
        sa.Column("processor_compatibility_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("ownership_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("intended_action", sa.String(length=16), nullable=False),
        sa.Column("target_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("state", sa.String(length=24), nullable=False),
        sa.Column("outcome_code", sa.String(length=80)),
        sa.Column("observed_fingerprint", sa.LargeBinary(length=32)),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_transition_actor_id", sa.UUID()),
        sa.Column("last_audit_correlation_id", sa.UUID()),
        sa.Column("last_transition_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("created_by_actor_id", sa.UUID(), nullable=False),
        sa.Column("audit_correlation_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_r7_comp_target_schema_version"),
        sa.CheckConstraint(
            "(cleanup_event_id IS NOT NULL)::int + (rollback_event_id IS NOT NULL)::int = 1",
            name="ck_r7_comp_target_exact_event",
        ),
        sa.CheckConstraint("ordinal BETWEEN 1 AND 500", name="ck_r7_comp_target_ordinal"),
        sa.CheckConstraint(
            "target_kind IN ('temporary_result', 'catalogue_quarantine', "
            "'catalogue_original', 'catalogue_derivative')",
            name="ck_r7_comp_target_kind",
        ),
        sa.CheckConstraint("intended_action = 'delete'", name="ck_r7_comp_target_action"),
        sa.CheckConstraint(
            "state IN ('planned', 'deleting', 'deleted', 'already_absent', 'residual', "
            "'blocked_current', 'cancelled')",
            name="ck_r7_comp_target_state",
        ),
        sa.CheckConstraint(
            "outcome_code IS NULL OR outcome_code ~ '^[a-z0-9_]{1,80}$'",
            name="ck_r7_comp_target_outcome",
        ),
        sa.CheckConstraint("expected_byte_size > 0", name="ck_r7_comp_target_byte_size"),
        sa.CheckConstraint(
            "expected_media_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="ck_r7_comp_target_media_type",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_r7_comp_target_attempts"),
        sa.CheckConstraint(
            "(state IN ('planned', 'deleting') AND outcome_code IS NULL AND deleted_at IS NULL) "
            "OR (state = 'deleted' AND outcome_code = 'deleted' AND deleted_at IS NOT NULL) "
            "OR (state IN ('already_absent', 'residual', 'blocked_current', 'cancelled') "
            "AND outcome_code IS NOT NULL AND deleted_at IS NULL)",
            name="ck_r7_comp_target_outcome_shape",
        ),
        sa.CheckConstraint(
            "octet_length(expected_checksum) = 32",
            name="ck_expected_checksum_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(processor_compatibility_fingerprint) = 32",
            name="ck_processor_compatibility_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(ownership_fingerprint) = 32",
            name="ck_ownership_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(target_fingerprint) = 32",
            name="ck_target_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "observed_fingerprint IS NULL OR octet_length(observed_fingerprint) = 32",
            name="ck_observed_fingerprint_sha256",
        ),
        sa.ForeignKeyConstraint(
            ["cleanup_event_id"], ["r7_cleanup_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rollback_event_id"], ["r7_rollback_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["job_id"], ["r7_media_recovery_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["candidate_registration_id"],
            ["r7_candidate_registration_operations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"], ["catalogue_media.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["last_transition_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "cleanup_event_id", "ordinal", name="uq_r7_comp_target_cleanup_ordinal"
        ),
        sa.UniqueConstraint(
            "rollback_event_id", "ordinal", name="uq_r7_comp_target_rollback_ordinal"
        ),
        sa.UniqueConstraint("target_fingerprint", name="uq_r7_comp_target_fingerprint"),
    )
    op.create_index(
        "ix_r7_comp_target_cleanup_state",
        "r7_compensation_targets",
        ["cleanup_event_id", "state", "ordinal"],
    )
    op.create_index(
        "ix_r7_comp_target_rollback_state",
        "r7_compensation_targets",
        ["rollback_event_id", "state", "ordinal"],
    )
    op.create_index(
        "ix_r7_comp_target_registration",
        "r7_compensation_targets",
        ["candidate_registration_id", "ordinal"],
    )

    op.execute(
        """
        CREATE FUNCTION r7_validate_compensation_authorization_insert() RETURNS trigger AS $$
        DECLARE
            event_job_id uuid;
            event_reference text;
            actor record;
            owner_id uuid;
        BEGIN
            IF NEW.cleanup_event_id IS NOT NULL THEN
                SELECT e.job_id, e.authorization_reference
                  INTO event_job_id, event_reference
                  FROM r7_cleanup_events e WHERE e.id = NEW.cleanup_event_id;
            ELSE
                SELECT e.job_id, e.authorization_reference
                  INTO event_job_id, event_reference
                  FROM r7_rollback_events e WHERE e.id = NEW.rollback_event_id;
            END IF;
            SELECT j.authorized_owner_user_id INTO owner_id
              FROM r7_media_recovery_jobs j WHERE j.id = event_job_id;
            SELECT actor_kind, authority_kind, user_id, operation_kind INTO actor
              FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
            IF event_job_id IS NULL OR owner_id IS DISTINCT FROM NEW.owner_user_id
               OR event_reference IS DISTINCT FROM NEW.authorization_reference
               OR actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.user_id IS DISTINCT FROM owner_id
               OR actor.operation_kind IS DISTINCT FROM (CASE
                    WHEN NEW.cleanup_event_id IS NOT NULL THEN 'cleanup_transition'
                    ELSE 'rollback_transition' END)
               OR NOT EXISTS (
                    SELECT 1 FROM users u WHERE u.id = owner_id
                    AND u.status = 'active' AND u.deleted_at IS NULL AND u.is_owner_admin
               ) THEN
                RAISE EXCEPTION 'R7 compensation authorization is invalid'
                    USING ERRCODE = '42501';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_authorization_lineage "
        "BEFORE INSERT ON r7_compensation_authorizations "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_compensation_authorization_insert()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_authorization_immutable "
        "BEFORE UPDATE ON r7_compensation_authorizations "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_immutable_mutation()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_authorization_durable_delete "
        "BEFORE DELETE ON r7_compensation_authorizations "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_durable_delete()"
    )

    op.execute(
        """
        CREATE FUNCTION r7_validate_compensation_target_insert() RETURNS trigger AS $$
        DECLARE
            event_record record;
            registration record;
            actor record;
        BEGIN
            IF NEW.cleanup_event_id IS NOT NULL THEN
                SELECT job_id, candidate_registration_id INTO event_record
                  FROM r7_cleanup_events WHERE id = NEW.cleanup_event_id;
            ELSE
                SELECT job_id, candidate_registration_id INTO event_record
                  FROM r7_rollback_events WHERE id = NEW.rollback_event_id;
            END IF;
            SELECT job_id, catalogue_media_id INTO registration
              FROM r7_candidate_registration_operations
             WHERE id = NEW.candidate_registration_id;
            SELECT actor_kind, authority_kind, user_id, operation_kind INTO actor
              FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
            IF event_record.job_id IS NULL OR registration.job_id IS NULL
               OR event_record.job_id IS DISTINCT FROM NEW.job_id
               OR event_record.candidate_registration_id IS DISTINCT FROM NEW.candidate_registration_id
               OR registration.job_id IS DISTINCT FROM NEW.job_id
               OR (NEW.catalogue_media_id IS NOT NULL
                   AND registration.catalogue_media_id IS DISTINCT FROM NEW.catalogue_media_id)
               OR (NEW.target_kind IN ('catalogue_original', 'catalogue_derivative')
                   AND NEW.catalogue_media_id IS NULL)
               OR actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.operation_kind IS DISTINCT FROM (CASE
                    WHEN NEW.cleanup_event_id IS NOT NULL THEN 'cleanup_transition'
                    ELSE 'rollback_transition' END)
               OR NEW.protected_object_reference LIKE '%*%'
               OR NEW.protected_object_reference LIKE '/%'
               OR NEW.protected_object_reference LIKE '%/' THEN
                RAISE EXCEPTION 'R7 compensation target lineage is invalid'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_validate_compensation_target_update() RETURNS trigger AS $$
        DECLARE
            actor record;
            immutable_new jsonb;
            immutable_old jsonb;
            allowed boolean;
        BEGIN
            immutable_new := to_jsonb(NEW) - ARRAY[
                'state', 'outcome_code', 'observed_fingerprint', 'attempt_count',
                'last_attempt_at', 'last_transition_actor_id',
                'last_audit_correlation_id', 'last_transition_at', 'deleted_at'
            ];
            immutable_old := to_jsonb(OLD) - ARRAY[
                'state', 'outcome_code', 'observed_fingerprint', 'attempt_count',
                'last_attempt_at', 'last_transition_actor_id',
                'last_audit_correlation_id', 'last_transition_at', 'deleted_at'
            ];
            IF immutable_new IS DISTINCT FROM immutable_old THEN
                RAISE EXCEPTION 'R7 compensation target facts are immutable'
                    USING ERRCODE = '55000';
            END IF;
            allowed := (OLD.state = 'planned' AND NEW.state IN (
                    'deleting', 'already_absent', 'residual', 'blocked_current', 'cancelled'
                )) OR (OLD.state = 'deleting' AND NEW.state IN (
                    'deleted', 'already_absent', 'residual', 'blocked_current', 'cancelled'
                ));
            IF NOT allowed OR NEW.state = OLD.state
               OR NEW.attempt_count < OLD.attempt_count
               OR NEW.attempt_count > OLD.attempt_count + 1
               OR NEW.last_transition_actor_id IS NULL
               OR NEW.last_audit_correlation_id IS NULL
               OR NEW.last_transition_at IS NULL THEN
                RAISE EXCEPTION 'R7 compensation target transition is invalid'
                    USING ERRCODE = '55000';
            END IF;
            SELECT actor_kind, authority_kind, non_user_identity, operation_kind INTO actor
              FROM r7_operation_actors WHERE id = NEW.last_transition_actor_id;
            IF NEW.cleanup_event_id IS NOT NULL THEN
                IF actor.operation_kind IS DISTINCT FROM 'cleanup_transition' OR NOT (
                    (actor.actor_kind = 'worker' AND actor.authority_kind = 'bounded_worker'
                     AND actor.non_user_identity = 'r7-ingress-worker')
                    OR (actor.actor_kind = 'system_recovery'
                        AND actor.authority_kind = 'system_recovery'
                        AND actor.non_user_identity = 'r7-recovery')
                ) THEN
                    RAISE EXCEPTION 'R7 cleanup target actor is invalid'
                        USING ERRCODE = '42501';
                END IF;
            ELSIF actor.actor_kind IS DISTINCT FROM 'system_recovery'
               OR actor.authority_kind IS DISTINCT FROM 'system_recovery'
               OR actor.non_user_identity IS DISTINCT FROM 'r7-recovery'
               OR actor.operation_kind IS DISTINCT FROM 'rollback_transition' THEN
                RAISE EXCEPTION 'R7 rollback target actor is invalid'
                    USING ERRCODE = '42501';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_target_lineage "
        "BEFORE INSERT ON r7_compensation_targets "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_compensation_target_insert()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_target_transition "
        "BEFORE UPDATE ON r7_compensation_targets "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_compensation_target_update()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_comp_target_durable_delete "
        "BEFORE DELETE ON r7_compensation_targets "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_durable_delete()"
    )

    _replace_state_transition_function(executing_can_cancel=True)


def downgrade() -> None:
    connection = op.get_bind()
    target_count = connection.scalar(sa.text("SELECT count(*) FROM r7_compensation_targets"))
    authorization_count = connection.scalar(
        sa.text("SELECT count(*) FROM r7_compensation_authorizations")
    )
    resumed_count = connection.scalar(
        sa.text(
            "SELECT (SELECT count(*) FROM r7_cleanup_events "
            "WHERE resumes_cleanup_event_id IS NOT NULL) + "
            "(SELECT count(*) FROM r7_rollback_events "
            "WHERE resumes_rollback_event_id IS NOT NULL OR target_count IS NOT NULL)"
        )
    )
    if any(int(value or 0) for value in (target_count, authorization_count, resumed_count)):
        raise RuntimeError("R7G data-bearing downgrade requires a compatible forward fix")

    _replace_state_transition_function(executing_can_cancel=False)
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_comp_target_durable_delete ON r7_compensation_targets"
    )
    op.execute("DROP TRIGGER IF EXISTS trg_r7_comp_target_transition ON r7_compensation_targets")
    op.execute("DROP TRIGGER IF EXISTS trg_r7_comp_target_lineage ON r7_compensation_targets")
    op.execute("DROP FUNCTION IF EXISTS r7_validate_compensation_target_update()")
    op.execute("DROP FUNCTION IF EXISTS r7_validate_compensation_target_insert()")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_comp_authorization_durable_delete "
        "ON r7_compensation_authorizations"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_comp_authorization_immutable "
        "ON r7_compensation_authorizations"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_comp_authorization_lineage ON r7_compensation_authorizations"
    )
    op.execute("DROP FUNCTION IF EXISTS r7_validate_compensation_authorization_insert()")
    op.drop_index("ix_r7_comp_target_registration", table_name="r7_compensation_targets")
    op.drop_index("ix_r7_comp_target_rollback_state", table_name="r7_compensation_targets")
    op.drop_index("ix_r7_comp_target_cleanup_state", table_name="r7_compensation_targets")
    op.drop_table("r7_compensation_targets")
    op.drop_index("ix_r7_comp_auth_rollback_created", table_name="r7_compensation_authorizations")
    op.drop_index("ix_r7_comp_auth_cleanup_created", table_name="r7_compensation_authorizations")
    op.drop_table("r7_compensation_authorizations")
    op.drop_constraint("ck_r7_rollback_target_count", "r7_rollback_events", type_="check")
    op.drop_constraint("ck_r7_rollback_not_self_resume", "r7_rollback_events", type_="check")
    op.drop_constraint("uq_r7_rollback_resume", "r7_rollback_events", type_="unique")
    op.drop_constraint("fk_r7_rollback_resume", "r7_rollback_events", type_="foreignkey")
    op.drop_column("r7_rollback_events", "target_count")
    op.drop_column("r7_rollback_events", "resumes_rollback_event_id")
    op.drop_constraint("ck_r7_cleanup_not_self_resume", "r7_cleanup_events", type_="check")
    op.drop_constraint("uq_r7_cleanup_resume", "r7_cleanup_events", type_="unique")
    op.drop_constraint("fk_r7_cleanup_resume", "r7_cleanup_events", type_="foreignkey")
    op.drop_column("r7_cleanup_events", "resumes_cleanup_event_id")
