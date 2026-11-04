"""R7G exact compensation targets and authorizations.

Revision ID: 20261103_0076
Revises: 20261103_0075
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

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


def _replace_compensation_transition_validator(*, planned_failure_outcome: bool) -> None:
    """Keep compensation failure evidence truthful before and during execution."""

    op.execute("DROP TRIGGER IF EXISTS trg_r7_cleanup_events_state_transition ON r7_cleanup_events")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_rollback_events_state_transition ON r7_rollback_events"
    )
    op.execute("DROP FUNCTION IF EXISTS r7_validate_compensation_state_transition()")
    if not planned_failure_outcome:
        for table_name in ("r7_cleanup_events", "r7_rollback_events"):
            op.execute(
                f"CREATE TRIGGER trg_{table_name}_state_transition "
                f"BEFORE UPDATE ON {table_name} "
                "FOR EACH ROW EXECUTE FUNCTION r7_validate_state_transition()"
            )
        return

    op.execute(
        r"""
        CREATE FUNCTION r7_validate_compensation_state_transition() RETURNS trigger AS $$
        DECLARE
            actor record;
            immutable_new jsonb;
            immutable_old jsonb;
            actor_valid boolean := false;
            expected_operation text;
        BEGIN
            immutable_new := to_jsonb(NEW) - ARRAY[
                'state', 'lock_version', 'last_transition_actor_id',
                'last_audit_correlation_id', 'last_transition_idempotency_key',
                'last_transition_fingerprint', 'last_transition_from_state',
                'last_transition_at', 'failure_code', 'updated_at',
                'result_fingerprint', 'residual_count'
            ];
            immutable_old := to_jsonb(OLD) - ARRAY[
                'state', 'lock_version', 'last_transition_actor_id',
                'last_audit_correlation_id', 'last_transition_idempotency_key',
                'last_transition_fingerprint', 'last_transition_from_state',
                'last_transition_at', 'failure_code', 'updated_at',
                'result_fingerprint', 'residual_count'
            ];
            IF immutable_new IS DISTINCT FROM immutable_old THEN
                RAISE EXCEPTION 'R7 immutable orchestration facts cannot be changed'
                    USING ERRCODE = '55000';
            END IF;

            IF NEW.lock_version <> OLD.lock_version + 1
               OR NEW.state = OLD.state
               OR NEW.last_transition_actor_id IS NULL
               OR NEW.last_audit_correlation_id IS NULL
               OR NEW.last_transition_idempotency_key IS NULL
               OR NEW.last_transition_fingerprint IS NULL
               OR octet_length(NEW.last_transition_fingerprint) <> 32
               OR NEW.last_transition_from_state IS DISTINCT FROM OLD.state
               OR NEW.last_transition_at IS NULL THEN
                RAISE EXCEPTION 'R7 state transition evidence is incomplete'
                    USING ERRCODE = '55000';
            END IF;

            IF NOT r7_state_transition_allowed(TG_TABLE_NAME, OLD.state, NEW.state) THEN
                RAISE EXCEPTION 'R7 state transition is not allowed'
                    USING ERRCODE = '55000';
            END IF;
            IF (NEW.state IN ('partial', 'failed')) <> (NEW.failure_code IS NOT NULL)
               OR (NEW.failure_code IS NOT NULL
                   AND NEW.failure_code !~ '^[a-z0-9_]{1,80}$') THEN
                RAISE EXCEPTION 'R7 transition failure outcome is invalid'
                    USING ERRCODE = '23514';
            END IF;

            IF (OLD.state = 'executing'
                    AND NEW.state IN ('completed', 'partial', 'failed'))
               OR (OLD.state = 'planned' AND NEW.state = 'failed') THEN
                IF OLD.result_fingerprint IS NOT NULL OR OLD.residual_count IS NOT NULL
                   OR NEW.result_fingerprint IS NULL
                   OR octet_length(NEW.result_fingerprint) <> 32
                   OR NEW.residual_count IS NULL OR NEW.residual_count < 0
                   OR (NEW.state = 'completed' AND NEW.residual_count <> 0)
                   OR (NEW.state = 'partial' AND NEW.residual_count = 0) THEN
                    RAISE EXCEPTION 'R7 compensation outcome is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF NEW.result_fingerprint IS DISTINCT FROM OLD.result_fingerprint
               OR NEW.residual_count IS DISTINCT FROM OLD.residual_count THEN
                RAISE EXCEPTION 'R7 compensation outcome edge is invalid'
                    USING ERRCODE = '23514';
            END IF;

            expected_operation := CASE
                WHEN TG_TABLE_NAME = 'r7_cleanup_events' THEN 'cleanup_transition'
                ELSE 'rollback_transition'
            END;
            SELECT actor_kind, authority_kind, user_id, non_user_identity, operation_kind
              INTO actor FROM r7_operation_actors WHERE id = NEW.last_transition_actor_id;
            IF NOT FOUND OR actor.operation_kind IS DISTINCT FROM expected_operation THEN
                RAISE EXCEPTION 'R7 transition actor operation is invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF TG_TABLE_NAME = 'r7_cleanup_events' THEN
                actor_valid := (actor.actor_kind = 'worker'
                        AND actor.non_user_identity = 'r7-ingress-worker')
                    OR (actor.actor_kind = 'system_recovery'
                        AND actor.non_user_identity = 'r7-recovery')
                    OR (actor.actor_kind = 'user' AND actor.authority_kind = 'owner'
                        AND EXISTS (SELECT 1 FROM users u WHERE u.id = actor.user_id
                            AND u.status = 'active' AND u.is_owner_admin));
            ELSE
                actor_valid := (actor.actor_kind = 'system_recovery'
                        AND actor.non_user_identity = 'r7-recovery')
                    OR (actor.actor_kind = 'user' AND actor.authority_kind = 'owner'
                        AND EXISTS (SELECT 1 FROM users u WHERE u.id = actor.user_id
                            AND u.status = 'active' AND u.is_owner_admin));
            END IF;
            IF NOT actor_valid THEN
                RAISE EXCEPTION 'R7 transition actor authority is invalid'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table_name in ("r7_cleanup_events", "r7_rollback_events"):
        op.execute(
            f"CREATE TRIGGER trg_{table_name}_state_transition "
            f"BEFORE UPDATE ON {table_name} "
            "FOR EACH ROW EXECUTE FUNCTION r7_validate_compensation_state_transition()"
        )


def upgrade() -> None:
    # 0076 is unreleased and independently unaccepted.  The closeout relies on
    # database-computed SHA-256 seals so direct SQL cannot forge Python facts.
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.add_column("r7_cleanup_events", sa.Column("resumes_cleanup_event_id", sa.UUID()))
    op.add_column(
        "r7_cleanup_events",
        sa.Column("subject_facts_fingerprint", sa.LargeBinary(length=32)),
    )
    op.add_column(
        "r7_cleanup_events",
        sa.Column("processor_compatibility_fingerprint", sa.LargeBinary(length=32)),
    )
    op.add_column("r7_cleanup_events", sa.Column("chain_id", sa.UUID()))
    op.add_column("r7_cleanup_events", sa.Column("chain_attempt_offset", sa.SmallInteger()))
    op.add_column("r7_cleanup_events", sa.Column("chain_attempt_limit", sa.SmallInteger()))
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
    op.create_check_constraint(
        "ck_r7_cleanup_closeout_shape",
        "r7_cleanup_events",
        "(resumes_cleanup_event_id IS NULL AND subject_facts_fingerprint IS NULL AND "
        "processor_compatibility_fingerprint IS NULL AND chain_id IS NULL AND "
        "chain_attempt_offset IS NULL AND chain_attempt_limit IS NULL) OR "
        "(subject_facts_fingerprint IS NOT NULL AND "
        "octet_length(subject_facts_fingerprint) = 32 AND "
        "processor_compatibility_fingerprint IS NOT NULL AND "
        "octet_length(processor_compatibility_fingerprint) = 32 AND chain_id IS NOT NULL AND "
        "chain_attempt_offset >= 0 AND chain_attempt_limit IN (3, 4) AND "
        "chain_attempt_offset < chain_attempt_limit)",
    )

    op.add_column("r7_rollback_events", sa.Column("resumes_rollback_event_id", sa.UUID()))
    op.add_column("r7_rollback_events", sa.Column("target_count", sa.Integer()))
    op.add_column(
        "r7_rollback_events",
        sa.Column("subject_facts_fingerprint", sa.LargeBinary(length=32)),
    )
    op.add_column(
        "r7_rollback_events",
        sa.Column("processor_compatibility_fingerprint", sa.LargeBinary(length=32)),
    )
    op.add_column("r7_rollback_events", sa.Column("chain_id", sa.UUID()))
    op.add_column("r7_rollback_events", sa.Column("chain_attempt_offset", sa.SmallInteger()))
    op.add_column("r7_rollback_events", sa.Column("chain_attempt_limit", sa.SmallInteger()))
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
    op.create_check_constraint(
        "ck_r7_rollback_closeout_shape",
        "r7_rollback_events",
        "(resumes_rollback_event_id IS NULL AND subject_facts_fingerprint IS NULL AND "
        "processor_compatibility_fingerprint IS NULL AND chain_id IS NULL AND "
        "chain_attempt_offset IS NULL AND chain_attempt_limit IS NULL) OR "
        "(subject_facts_fingerprint IS NOT NULL AND "
        "octet_length(subject_facts_fingerprint) = 32 AND "
        "processor_compatibility_fingerprint IS NOT NULL AND "
        "octet_length(processor_compatibility_fingerprint) = 32 AND chain_id IS NOT NULL AND "
        "chain_attempt_offset >= 0 AND chain_attempt_limit IN (3, 4) AND "
        "chain_attempt_offset < chain_attempt_limit)",
    )

    op.create_table(
        "r7_owner_recovery_grants",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("issued_session_id", sa.UUID(), nullable=False),
        sa.Column("owner_actor_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("idempotency_key", sa.UUID(), nullable=False),
        sa.Column("manifest_version", sa.String(length=80), nullable=False),
        sa.Column("manifest_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("graph_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("nonce_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("grant_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("authorization_reference", sa.String(length=200), nullable=False),
        sa.Column("manifest_payload", postgresql.JSONB(), nullable=False),
        sa.Column("prior_event_map", postgresql.JSONB(), nullable=False),
        sa.Column("expected_event_map", postgresql.JSONB(), nullable=False),
        sa.Column("target_manifest_map", postgresql.JSONB(), nullable=False),
        sa.Column("subject_count", sa.SmallInteger(), nullable=False),
        sa.Column("extended_batch_authorized", sa.Boolean(), nullable=False),
        sa.Column("audit_correlation_id", sa.UUID(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("result_fingerprint", sa.LargeBinary(length=32)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_r7_owner_grant_schema_version"),
        sa.CheckConstraint(
            "action IN ('execute', 'cancel', 'resume', 'extended_attempt')",
            name="ck_r7_owner_grant_action",
        ),
        sa.CheckConstraint("state IN ('issued', 'consumed')", name="ck_r7_owner_grant_state"),
        sa.CheckConstraint("subject_count BETWEEN 1 AND 25", name="ck_r7_owner_grant_subjects"),
        sa.CheckConstraint(
            "subject_count <= 10 OR extended_batch_authorized",
            name="ck_r7_owner_grant_extended_batch",
        ),
        sa.CheckConstraint(
            "char_length(btrim(manifest_version)) > 0",
            name="ck_r7_owner_grant_manifest_version",
        ),
        sa.CheckConstraint(
            "char_length(btrim(authorization_reference)) > 0",
            name="ck_r7_owner_grant_reference",
        ),
        sa.CheckConstraint(
            "(state = 'issued' AND consumed_at IS NULL AND result_fingerprint IS NULL) OR "
            "(state = 'consumed' AND consumed_at IS NOT NULL AND result_fingerprint IS NOT NULL)",
            name="ck_r7_owner_grant_consumption",
        ),
        sa.CheckConstraint(
            "octet_length(manifest_fingerprint) = 32",
            name="ck_r7_owner_grant_manifest_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(graph_fingerprint) = 32",
            name="ck_r7_owner_grant_graph_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(nonce_fingerprint) = 32",
            name="ck_r7_owner_grant_nonce_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(grant_fingerprint) = 32",
            name="ck_r7_owner_grant_grant_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "result_fingerprint IS NULL OR octet_length(result_fingerprint) = 32",
            name="ck_r7_owner_grant_result_fingerprint_sha256",
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["owner_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_r7_owner_recovery_grant_idempotency"),
    )
    op.create_index(
        "ix_r7_owner_grant_owner_created",
        "r7_owner_recovery_grants",
        ["owner_user_id", "created_at"],
    )
    op.create_index(
        "ix_r7_owner_grant_expiry",
        "r7_owner_recovery_grants",
        ["state", "expires_at"],
    )

    op.create_table(
        "r7_compensation_authorizations",
        sa.Column("cleanup_event_id", sa.UUID()),
        sa.Column("rollback_event_id", sa.UUID()),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("authorization_kind", sa.String(length=24), nullable=False),
        sa.Column("owner_grant_id", sa.UUID(), nullable=False),
        sa.Column("prior_event_id", sa.UUID()),
        sa.Column("idempotency_key", sa.UUID(), nullable=False),
        sa.Column("manifest_version", sa.String(length=80), nullable=False),
        sa.Column("manifest_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("facts_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("target_manifest_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("processor_compatibility_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("subject_facts_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("chain_id", sa.UUID(), nullable=False),
        sa.Column("chain_attempt_offset", sa.SmallInteger(), nullable=False),
        sa.Column("chain_attempt_limit", sa.SmallInteger(), nullable=False),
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
        sa.CheckConstraint(
            "octet_length(target_manifest_fingerprint) = 32",
            name="ck_target_manifest_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(processor_compatibility_fingerprint) = 32",
            name="ck_processor_compatibility_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(subject_facts_fingerprint) = 32",
            name="ck_subject_facts_fingerprint_sha256",
        ),
        sa.CheckConstraint("chain_attempt_offset >= 0", name="ck_r7_comp_auth_chain_offset"),
        sa.CheckConstraint(
            "chain_attempt_limit IN (3, 4) AND chain_attempt_offset < chain_attempt_limit",
            name="ck_r7_comp_auth_chain_limit",
        ),
        sa.ForeignKeyConstraint(
            ["cleanup_event_id"], ["r7_cleanup_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rollback_event_id"], ["r7_rollback_events.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["owner_grant_id"], ["r7_owner_recovery_grants.id"], ondelete="RESTRICT"
        ),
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
        r"""
        CREATE FUNCTION r7_delimited_sha256(VARIADIC parts text[]) RETURNS bytea AS $$
            SELECT digest(convert_to(array_to_string(parts, E'\x1f', ''), 'UTF8'), 'sha256')
        $$ LANGUAGE sql IMMUTABLE;

        CREATE FUNCTION r7_comp_target_fingerprint(
            operation_id uuid,
            registration_id uuid,
            catalogue_media_id uuid,
            ordinal integer,
            target_kind text,
            protected_object_reference text,
            expected_checksum bytea,
            expected_byte_size bigint,
            expected_media_type text
        ) RETURNS bytea AS $$
            SELECT r7_delimited_sha256(
                'r7g1-target-v1', operation_id::text, registration_id::text,
                COALESCE(catalogue_media_id::text, ''), ordinal::text, target_kind,
                protected_object_reference, encode(expected_checksum, 'hex'),
                expected_byte_size::text, expected_media_type
            )
        $$ LANGUAGE sql IMMUTABLE;

        CREATE FUNCTION r7_comp_ownership_fingerprint(
            registration_id uuid,
            catalogue_media_id uuid,
            target_kind text,
            protected_object_reference text
        ) RETURNS bytea AS $$
            SELECT r7_delimited_sha256(
                'r7g1-ownership-v1', registration_id::text,
                COALESCE(catalogue_media_id::text, ''), target_kind,
                encode(digest(convert_to(protected_object_reference, 'UTF8'), 'sha256'), 'hex')
            )
        $$ LANGUAGE sql IMMUTABLE;

        CREATE FUNCTION r7_comp_target_manifest(event_id uuid, event_kind text) RETURNS bytea AS $$
            SELECT digest(
                convert_to(string_agg(
                    t.ordinal::text || ':' || encode(t.ownership_fingerprint, 'hex') || ':' ||
                    encode(t.target_fingerprint, 'hex'), '|' ORDER BY t.ordinal
                ), 'UTF8'),
                'sha256'
            )
              FROM r7_compensation_targets t
             WHERE (event_kind = 'cleanup' AND t.cleanup_event_id = event_id)
                OR (event_kind = 'rollback' AND t.rollback_event_id = event_id)
        $$ LANGUAGE sql STABLE;

        CREATE FUNCTION r7_comp_authorization_fingerprint(
            event_id uuid,
            authorization_kind text,
            manifest_fingerprint bytea,
            target_manifest_fingerprint bytea,
            processor_fingerprint bytea,
            subject_facts_fingerprint bytea,
            owner_grant_id uuid,
            prior_event_id uuid,
            chain_id uuid,
            chain_attempt_offset integer,
            chain_attempt_limit integer
        ) RETURNS bytea AS $$
            SELECT r7_delimited_sha256(
                'r7g1-authorization-v1', event_id::text, authorization_kind,
                encode(manifest_fingerprint, 'hex'), encode(target_manifest_fingerprint, 'hex'),
                encode(processor_fingerprint, 'hex'), encode(subject_facts_fingerprint, 'hex'),
                owner_grant_id::text, COALESCE(prior_event_id::text, ''), chain_id::text,
                chain_attempt_offset::text, chain_attempt_limit::text
            )
        $$ LANGUAGE sql IMMUTABLE;

        CREATE FUNCTION r7_owner_grant_fingerprint(
            owner_user_id uuid,
            action text,
            manifest_fingerprint bytea,
            graph_fingerprint bytea,
            nonce_fingerprint bytea,
            authorization_reference text,
            prior_event_map jsonb,
            expected_event_map jsonb,
            target_manifest_map jsonb,
            subject_count integer,
            extended_batch_authorized boolean
        ) RETURNS bytea AS $$
            SELECT r7_delimited_sha256(
                'r7g1-grant-v1', owner_user_id::text, action,
                encode(manifest_fingerprint, 'hex'), encode(graph_fingerprint, 'hex'),
                encode(nonce_fingerprint, 'hex'), authorization_reference,
                prior_event_map::text, expected_event_map::text, target_manifest_map::text,
                subject_count::text, extended_batch_authorized::text
            )
        $$ LANGUAGE sql IMMUTABLE;
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_validate_owner_recovery_grant_insert() RETURNS trigger AS $$
        DECLARE
            actor record;
            session_record record;
        BEGIN
            SELECT actor_kind, authority_kind, user_id, audit_correlation_id
              INTO actor FROM r7_operation_actors WHERE id = NEW.owner_actor_id;
            SELECT user_id, revoked_at, idle_expires_at, absolute_expires_at
              INTO session_record FROM sessions WHERE id = NEW.issued_session_id;
            IF actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.user_id IS DISTINCT FROM NEW.owner_user_id
               OR actor.audit_correlation_id IS DISTINCT FROM NEW.audit_correlation_id
               OR session_record.user_id IS DISTINCT FROM NEW.owner_user_id
               OR session_record.revoked_at IS NOT NULL
               OR session_record.idle_expires_at <= clock_timestamp()
               OR session_record.absolute_expires_at <= clock_timestamp()
               OR NEW.expires_at <= clock_timestamp()
               OR NOT EXISTS (
                    SELECT 1 FROM users u WHERE u.id = NEW.owner_user_id
                    AND u.status = 'active' AND u.deleted_at IS NULL AND u.is_owner_admin
               )
               OR NEW.manifest_payload->>'owner_user_id' IS DISTINCT FROM NEW.owner_user_id::text
               OR NEW.manifest_payload->>'owner_authorization_reference'
                    IS DISTINCT FROM NEW.authorization_reference
               OR NEW.grant_fingerprint IS DISTINCT FROM r7_owner_grant_fingerprint(
                    NEW.owner_user_id, NEW.action, NEW.manifest_fingerprint,
                    NEW.graph_fingerprint, NEW.nonce_fingerprint,
                    NEW.authorization_reference, NEW.prior_event_map,
                    NEW.expected_event_map, NEW.target_manifest_map,
                    NEW.subject_count, NEW.extended_batch_authorized
               ) THEN
                RAISE EXCEPTION 'R7 Owner recovery grant is invalid' USING ERRCODE = '42501';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE FUNCTION r7_validate_owner_recovery_grant_update() RETURNS trigger AS $$
        DECLARE
            session_record record;
        BEGIN
            SELECT user_id, revoked_at, idle_expires_at, absolute_expires_at
              INTO session_record FROM sessions WHERE id = NEW.issued_session_id;
            IF (to_jsonb(NEW) - ARRAY['state', 'consumed_at', 'result_fingerprint'])
               IS DISTINCT FROM
               (to_jsonb(OLD) - ARRAY['state', 'consumed_at', 'result_fingerprint'])
               OR OLD.state <> 'issued' OR NEW.state <> 'consumed'
               OR NEW.consumed_at IS NULL OR NEW.result_fingerprint IS NULL
               OR NEW.expires_at <= clock_timestamp()
               OR session_record.user_id IS DISTINCT FROM NEW.owner_user_id
               OR session_record.revoked_at IS NOT NULL
               OR session_record.idle_expires_at <= clock_timestamp()
               OR session_record.absolute_expires_at <= clock_timestamp()
               OR NOT EXISTS (
                    SELECT 1 FROM users u WHERE u.id = NEW.owner_user_id
                    AND u.status = 'active' AND u.deleted_at IS NULL AND u.is_owner_admin
               ) THEN
                RAISE EXCEPTION 'R7 Owner recovery grant transition is invalid'
                    USING ERRCODE = '55000';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_owner_grant_lineage BEFORE INSERT ON "
        "r7_owner_recovery_grants FOR EACH ROW EXECUTE FUNCTION "
        "r7_validate_owner_recovery_grant_insert()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_owner_grant_transition BEFORE UPDATE ON "
        "r7_owner_recovery_grants FOR EACH ROW EXECUTE FUNCTION "
        "r7_validate_owner_recovery_grant_update()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_owner_grant_durable_delete BEFORE DELETE ON "
        "r7_owner_recovery_grants FOR EACH ROW EXECUTE FUNCTION r7_reject_durable_delete()"
    )

    op.execute(
        """
        CREATE FUNCTION r7_validate_compensation_authorization_insert() RETURNS trigger AS $$
        DECLARE
            event_record record;
            actor record;
            owner_id uuid;
            grant_record record;
            grant_session record;
            target_count integer;
            min_ordinal integer;
            max_ordinal integer;
            computed_manifest bytea;
            computed_facts bytea;
            prior_record record;
            prior_background record;
        BEGIN
            IF NEW.cleanup_event_id IS NOT NULL THEN
                SELECT e.id, e.job_id, e.candidate_registration_id, e.authorization_reference,
                       e.state, e.request_fingerprint,
                       e.resumes_cleanup_event_id AS prior_event_id,
                       e.target_manifest_fingerprint AS target_manifest_fingerprint,
                       e.subject_facts_fingerprint, e.processor_compatibility_fingerprint,
                       e.chain_id, e.chain_attempt_offset, e.chain_attempt_limit
                  INTO event_record
                  FROM r7_cleanup_events e WHERE e.id = NEW.cleanup_event_id;
            ELSE
                SELECT e.id, e.job_id, e.candidate_registration_id, e.authorization_reference,
                       e.state, e.request_fingerprint,
                       e.resumes_rollback_event_id AS prior_event_id,
                       e.compensation_manifest_fingerprint AS target_manifest_fingerprint,
                       e.subject_facts_fingerprint, e.processor_compatibility_fingerprint,
                       e.chain_id, e.chain_attempt_offset, e.chain_attempt_limit
                  INTO event_record
                  FROM r7_rollback_events e WHERE e.id = NEW.rollback_event_id;
            END IF;
            SELECT j.authorized_owner_user_id INTO owner_id
              FROM r7_media_recovery_jobs j WHERE j.id = event_record.job_id;
            SELECT actor_kind, authority_kind, user_id, operation_kind INTO actor
              FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
            SELECT * INTO grant_record FROM r7_owner_recovery_grants
             WHERE id = NEW.owner_grant_id FOR UPDATE;
            SELECT user_id, revoked_at, idle_expires_at, absolute_expires_at
              INTO grant_session FROM sessions WHERE id = grant_record.issued_session_id;
            SELECT count(*), min(ordinal), max(ordinal)
              INTO target_count, min_ordinal, max_ordinal
              FROM r7_compensation_targets t
             WHERE (NEW.cleanup_event_id IS NOT NULL AND t.cleanup_event_id = NEW.cleanup_event_id)
                OR (NEW.rollback_event_id IS NOT NULL AND t.rollback_event_id = NEW.rollback_event_id);
            computed_manifest := r7_comp_target_manifest(
                event_record.id,
                CASE WHEN NEW.cleanup_event_id IS NOT NULL THEN 'cleanup' ELSE 'rollback' END
            );
            computed_facts := r7_comp_authorization_fingerprint(
                event_record.id, NEW.authorization_kind, NEW.manifest_fingerprint,
                NEW.target_manifest_fingerprint, NEW.processor_compatibility_fingerprint,
                NEW.subject_facts_fingerprint, NEW.owner_grant_id, NEW.prior_event_id,
                NEW.chain_id, NEW.chain_attempt_offset, NEW.chain_attempt_limit
            );
            IF event_record.id IS NULL OR owner_id IS DISTINCT FROM NEW.owner_user_id
               OR event_record.authorization_reference IS DISTINCT FROM NEW.authorization_reference
               OR actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.user_id IS DISTINCT FROM owner_id
               OR actor.operation_kind IS DISTINCT FROM (CASE
                    WHEN NEW.cleanup_event_id IS NOT NULL THEN 'cleanup_transition'
                    ELSE 'rollback_transition' END)
               OR NOT EXISTS (
                    SELECT 1 FROM users u WHERE u.id = owner_id
                    AND u.status = 'active' AND u.deleted_at IS NULL AND u.is_owner_admin
               )
               OR grant_record.id IS NULL OR grant_record.state <> 'consumed'
               OR grant_record.consumed_at IS NULL
               OR grant_record.result_fingerprint IS NULL
               OR grant_record.expires_at <= clock_timestamp()
               OR grant_session.user_id IS DISTINCT FROM owner_id
               OR grant_session.revoked_at IS NOT NULL
               OR grant_session.idle_expires_at <= clock_timestamp()
               OR grant_session.absolute_expires_at <= clock_timestamp()
               OR grant_record.owner_user_id IS DISTINCT FROM owner_id
               OR grant_record.owner_actor_id IS DISTINCT FROM NEW.created_by_actor_id
               OR grant_record.action IS DISTINCT FROM NEW.authorization_kind
               OR grant_record.manifest_version IS DISTINCT FROM NEW.manifest_version
               OR grant_record.manifest_fingerprint IS DISTINCT FROM NEW.manifest_fingerprint
               OR event_record.request_fingerprint IS DISTINCT FROM NEW.manifest_fingerprint
               OR grant_record.authorization_reference IS DISTINCT FROM NEW.authorization_reference
               OR grant_record.audit_correlation_id IS DISTINCT FROM NEW.audit_correlation_id
               OR grant_record.expected_event_map->>event_record.candidate_registration_id::text
                    IS DISTINCT FROM event_record.id::text
               OR grant_record.target_manifest_map->>event_record.candidate_registration_id::text
                    IS DISTINCT FROM encode(computed_manifest, 'hex')
               OR target_count <= 0 OR min_ordinal <> 1 OR max_ordinal <> target_count
               OR target_count IS DISTINCT FROM (
                    CASE WHEN NEW.cleanup_event_id IS NOT NULL
                         THEN (
                             SELECT cleanup_event.target_count
                             FROM r7_cleanup_events AS cleanup_event
                             WHERE cleanup_event.id = event_record.id
                         )
                         ELSE (
                             SELECT rollback_event.target_count
                             FROM r7_rollback_events AS rollback_event
                             WHERE rollback_event.id = event_record.id
                         )
                    END
               )
               OR computed_manifest IS DISTINCT FROM event_record.target_manifest_fingerprint
               OR NEW.target_manifest_fingerprint IS DISTINCT FROM computed_manifest
               OR NEW.processor_compatibility_fingerprint
                    IS DISTINCT FROM event_record.processor_compatibility_fingerprint
               OR NEW.processor_compatibility_fingerprint IS DISTINCT FROM
                    decode('d6b5d17b8a2ee691b55a0753656a0636fc17e3710200a22973ce625c3dae70d9', 'hex')
               OR NEW.subject_facts_fingerprint IS DISTINCT FROM event_record.subject_facts_fingerprint
               OR NEW.chain_id IS DISTINCT FROM event_record.chain_id
               OR NEW.chain_attempt_offset IS DISTINCT FROM event_record.chain_attempt_offset
               OR NEW.chain_attempt_limit IS DISTINCT FROM event_record.chain_attempt_limit
               OR (
                    NEW.authorization_kind <> 'cancel'
                    AND NEW.prior_event_id IS DISTINCT FROM event_record.prior_event_id
               )
               OR NEW.facts_fingerprint IS DISTINCT FROM computed_facts THEN
                RAISE EXCEPTION 'R7 compensation authorization is invalid'
                    USING ERRCODE = '42501';
            END IF;

            IF NEW.authorization_kind = 'cancel' THEN
                IF event_record.state NOT IN ('planned', 'executing')
                   OR NEW.prior_event_id IS DISTINCT FROM event_record.id
                   OR NEW.chain_attempt_offset IS DISTINCT FROM event_record.chain_attempt_offset
                   OR NEW.chain_attempt_limit IS DISTINCT FROM event_record.chain_attempt_limit THEN
                    RAISE EXCEPTION 'R7 cancellation authorization parity is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF NEW.authorization_kind = 'execute' THEN
                IF NEW.prior_event_id IS NOT NULL OR NEW.chain_attempt_offset <> 0
                   OR NEW.chain_attempt_limit <> 3 THEN
                    RAISE EXCEPTION 'R7 execute authorization parity is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSE
                IF NEW.prior_event_id IS NULL THEN
                    RAISE EXCEPTION 'R7 successor authorization requires a prior event'
                        USING ERRCODE = '23514';
                END IF;
                IF NEW.cleanup_event_id IS NOT NULL THEN
                    SELECT e.job_id, e.candidate_registration_id, e.state, e.failure_code,
                           e.request_fingerprint,
                           e.subject_facts_fingerprint, e.chain_id,
                           e.chain_attempt_offset, e.chain_attempt_limit
                      INTO prior_record FROM r7_cleanup_events e WHERE e.id = NEW.prior_event_id;
                ELSE
                    SELECT e.job_id, e.candidate_registration_id, e.state, e.failure_code,
                           e.request_fingerprint,
                           e.subject_facts_fingerprint, e.chain_id,
                           e.chain_attempt_offset, e.chain_attempt_limit
                      INTO prior_record FROM r7_rollback_events e WHERE e.id = NEW.prior_event_id;
                END IF;
                SELECT b.attempts, b.max_attempts, b.status INTO prior_background
                  FROM background_jobs b
                 WHERE b.idempotency_key = (
                    CASE WHEN NEW.cleanup_event_id IS NOT NULL THEN 'r7g-cleanup:'
                         ELSE 'r7g-rollback:' END
                 ) || NEW.prior_event_id::text;
                IF prior_record.job_id IS DISTINCT FROM event_record.job_id
                   OR prior_record.candidate_registration_id
                        IS DISTINCT FROM event_record.candidate_registration_id
                   OR prior_record.subject_facts_fingerprint
                        IS DISTINCT FROM event_record.subject_facts_fingerprint
                   OR prior_record.request_fingerprint IS DISTINCT FROM NEW.manifest_fingerprint
                   OR prior_record.chain_id IS DISTINCT FROM NEW.chain_id
                   OR NEW.chain_attempt_offset IS DISTINCT FROM
                        (prior_record.chain_attempt_offset + COALESCE(prior_background.attempts, 0))
                   OR prior_record.state NOT IN ('cancelled', 'partial', 'failed') THEN
                    RAISE EXCEPTION 'R7 successor lineage is invalid' USING ERRCODE = '23514';
                END IF;
                IF NEW.authorization_kind = 'resume' AND (
                    NEW.chain_attempt_limit <> 3 OR NEW.chain_attempt_offset >= 3
                    OR (prior_record.state = 'failed'
                        AND prior_record.failure_code = 'recovery_attempts_exhausted')
                ) THEN
                    RAISE EXCEPTION 'R7 resume attempt budget is exhausted'
                        USING ERRCODE = '23514';
                ELSIF NEW.authorization_kind = 'extended_attempt' AND (
                    prior_record.state <> 'failed'
                    OR prior_record.failure_code <> 'recovery_attempts_exhausted'
                    OR prior_record.chain_attempt_limit <> 3
                    OR NEW.chain_attempt_offset <> 3 OR NEW.chain_attempt_limit <> 4
                    OR EXISTS (
                        SELECT 1 FROM r7_compensation_authorizations a
                         WHERE a.chain_id = NEW.chain_id
                           AND a.authorization_kind = 'extended_attempt'
                    )
                ) THEN
                    RAISE EXCEPTION 'R7 extended attempt authorization is invalid'
                        USING ERRCODE = '23514';
                END IF;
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
        """
        CREATE FUNCTION r7_validate_consumed_grant_result_set() RETURNS trigger AS $$
        DECLARE
            grant_id uuid;
            grant_record record;
            authorization_count integer;
            background_count integer;
            expected_count integer;
        BEGIN
            grant_id := COALESCE(
                (to_jsonb(NEW)->>'owner_grant_id')::uuid,
                (to_jsonb(NEW)->>'id')::uuid
            );
            SELECT * INTO grant_record FROM r7_owner_recovery_grants WHERE id = grant_id;
            IF grant_record.id IS NULL OR grant_record.state <> 'consumed' THEN
                RETURN NULL;
            END IF;
            SELECT count(*) INTO authorization_count
              FROM r7_compensation_authorizations a
             WHERE a.owner_grant_id = grant_record.id;
            SELECT count(*) INTO expected_count
              FROM jsonb_object_keys(grant_record.expected_event_map);
            IF expected_count IS DISTINCT FROM grant_record.subject_count
               OR (SELECT count(*) FROM jsonb_object_keys(grant_record.target_manifest_map))
                    IS DISTINCT FROM grant_record.subject_count THEN
                RAISE EXCEPTION 'R7 consumed grant map cardinality is invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF grant_record.action = 'cancel' THEN
                IF authorization_count <> 1 OR NOT EXISTS (
                    SELECT 1 FROM r7_compensation_authorizations a
                     WHERE a.owner_grant_id = grant_record.id
                       AND a.authorization_kind = 'cancel'
                       AND a.owner_user_id = grant_record.owner_user_id
                       AND a.facts_fingerprint = grant_record.result_fingerprint
                ) THEN
                    RAISE EXCEPTION 'R7 consumed cancellation grant is incomplete'
                        USING ERRCODE = '23514';
                END IF;
                RETURN NULL;
            END IF;
            IF authorization_count <> grant_record.subject_count OR EXISTS (
                SELECT 1
                  FROM jsonb_each_text(grant_record.expected_event_map) expected(registration_id, event_id)
                 WHERE NOT EXISTS (
                    SELECT 1
                      FROM r7_compensation_authorizations a
                      LEFT JOIN r7_cleanup_events cleanup ON cleanup.id = a.cleanup_event_id
                      LEFT JOIN r7_rollback_events rollback ON rollback.id = a.rollback_event_id
                     WHERE a.owner_grant_id = grant_record.id
                       AND a.authorization_kind = grant_record.action
                       AND a.owner_user_id = grant_record.owner_user_id
                       AND COALESCE(cleanup.id, rollback.id)::text = expected.event_id
                       AND COALESCE(
                            cleanup.candidate_registration_id,
                            rollback.candidate_registration_id
                       )::text = expected.registration_id
                       AND encode(a.target_manifest_fingerprint, 'hex') =
                            grant_record.target_manifest_map->>expected.registration_id
                 )
            ) THEN
                RAISE EXCEPTION 'R7 consumed grant authorization set is incomplete'
                    USING ERRCODE = '23514';
            END IF;
            SELECT count(*) INTO background_count
              FROM background_jobs b
             WHERE EXISTS (
                SELECT 1 FROM jsonb_each_text(grant_record.expected_event_map) expected
                 WHERE b.idempotency_key IN (
                    'r7g-cleanup:' || expected.value,
                    'r7g-rollback:' || expected.value
                 )
             );
            IF background_count <> grant_record.subject_count THEN
                RAISE EXCEPTION 'R7 consumed grant background set is incomplete'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE CONSTRAINT TRIGGER trg_r7_owner_grant_consumed_set "
        "AFTER INSERT OR UPDATE ON r7_owner_recovery_grants "
        "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION "
        "r7_validate_consumed_grant_result_set()"
    )
    op.execute(
        "CREATE CONSTRAINT TRIGGER trg_r7_comp_authorization_consumed_set "
        "AFTER INSERT ON r7_compensation_authorizations "
        "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION "
        "r7_validate_consumed_grant_result_set()"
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
            job_owner_id uuid;
            expected_key text;
            expected_target_fingerprint bytea;
            expected_ownership_fingerprint bytea;
        BEGIN
            IF NEW.cleanup_event_id IS NOT NULL THEN
                SELECT job_id, candidate_registration_id, target_count,
                       processor_compatibility_fingerprint INTO event_record
                  FROM r7_cleanup_events WHERE id = NEW.cleanup_event_id;
            ELSE
                SELECT job_id, candidate_registration_id, target_count,
                       processor_compatibility_fingerprint INTO event_record
                  FROM r7_rollback_events WHERE id = NEW.rollback_event_id;
            END IF;
            SELECT job_id, catalogue_media_id, temporary_storage_key,
                   intended_quarantine_storage_key INTO registration
              FROM r7_candidate_registration_operations
             WHERE id = NEW.candidate_registration_id;
            SELECT actor_kind, authority_kind, user_id, operation_kind INTO actor
              FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
            SELECT authorized_owner_user_id INTO job_owner_id
              FROM r7_media_recovery_jobs WHERE id = NEW.job_id;
            IF NEW.target_kind = 'temporary_result' THEN
                expected_key := registration.temporary_storage_key;
            ELSIF NEW.target_kind = 'catalogue_quarantine' THEN
                expected_key := registration.intended_quarantine_storage_key;
            ELSIF NEW.target_kind = 'catalogue_original' THEN
                SELECT original_storage_key INTO expected_key FROM catalogue_media
                 WHERE id = NEW.catalogue_media_id;
            ELSIF NEW.target_kind = 'catalogue_derivative' THEN
                SELECT storage_key INTO expected_key FROM catalogue_media_derivatives
                 WHERE catalogue_media_id = NEW.catalogue_media_id
                   AND storage_key = NEW.protected_object_reference;
            END IF;
            expected_target_fingerprint := r7_comp_target_fingerprint(
                COALESCE(NEW.cleanup_event_id, NEW.rollback_event_id),
                NEW.candidate_registration_id, NEW.catalogue_media_id, NEW.ordinal,
                NEW.target_kind, NEW.protected_object_reference, NEW.expected_checksum,
                NEW.expected_byte_size, NEW.expected_media_type
            );
            expected_ownership_fingerprint := r7_comp_ownership_fingerprint(
                NEW.candidate_registration_id, NEW.catalogue_media_id, NEW.target_kind,
                NEW.protected_object_reference
            );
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
               OR actor.user_id IS DISTINCT FROM job_owner_id
               OR actor.operation_kind IS DISTINCT FROM (CASE
                    WHEN NEW.cleanup_event_id IS NOT NULL THEN 'cleanup_transition'
                    ELSE 'rollback_transition' END)
               OR NEW.protected_object_reference LIKE '%*%'
               OR NEW.protected_object_reference LIKE '/%'
               OR NEW.protected_object_reference LIKE '%/'
               OR expected_key IS NULL
               OR expected_key IS DISTINCT FROM NEW.protected_object_reference
               OR NEW.ordinal > event_record.target_count
               OR NEW.processor_compatibility_fingerprint
                    IS DISTINCT FROM event_record.processor_compatibility_fingerprint
               OR NEW.processor_compatibility_fingerprint IS DISTINCT FROM
                    decode('d6b5d17b8a2ee691b55a0753656a0636fc17e3710200a22973ce625c3dae70d9', 'hex')
               OR NEW.target_fingerprint IS DISTINCT FROM expected_target_fingerprint
               OR NEW.ownership_fingerprint IS DISTINCT FROM expected_ownership_fingerprint
               OR EXISTS (
                    SELECT 1 FROM r7_compensation_authorizations a
                     WHERE (NEW.cleanup_event_id IS NOT NULL
                            AND a.cleanup_event_id = NEW.cleanup_event_id)
                        OR (NEW.rollback_event_id IS NOT NULL
                            AND a.rollback_event_id = NEW.rollback_event_id)
               ) THEN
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
    _replace_compensation_transition_validator(planned_failure_outcome=True)


def downgrade() -> None:
    connection = op.get_bind()
    target_count = connection.scalar(sa.text("SELECT count(*) FROM r7_compensation_targets"))
    authorization_count = connection.scalar(
        sa.text("SELECT count(*) FROM r7_compensation_authorizations")
    )
    grant_count = connection.scalar(sa.text("SELECT count(*) FROM r7_owner_recovery_grants"))
    resumed_count = connection.scalar(
        sa.text(
            "SELECT (SELECT count(*) FROM r7_cleanup_events "
            "WHERE resumes_cleanup_event_id IS NOT NULL) + "
            "(SELECT count(*) FROM r7_rollback_events "
            "WHERE resumes_rollback_event_id IS NOT NULL OR target_count IS NOT NULL)"
        )
    )
    if any(
        int(value or 0) for value in (target_count, authorization_count, grant_count, resumed_count)
    ):
        raise RuntimeError("R7G data-bearing downgrade requires a compatible forward fix")

    _replace_compensation_transition_validator(planned_failure_outcome=False)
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
        "DROP TRIGGER IF EXISTS trg_r7_comp_authorization_consumed_set "
        "ON r7_compensation_authorizations"
    )
    op.execute("DROP TRIGGER IF EXISTS trg_r7_owner_grant_consumed_set ON r7_owner_recovery_grants")
    op.execute("DROP FUNCTION IF EXISTS r7_validate_consumed_grant_result_set()")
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
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_owner_grant_durable_delete ON r7_owner_recovery_grants"
    )
    op.execute("DROP TRIGGER IF EXISTS trg_r7_owner_grant_transition ON r7_owner_recovery_grants")
    op.execute("DROP TRIGGER IF EXISTS trg_r7_owner_grant_lineage ON r7_owner_recovery_grants")
    op.execute("DROP FUNCTION IF EXISTS r7_validate_owner_recovery_grant_update()")
    op.execute("DROP FUNCTION IF EXISTS r7_validate_owner_recovery_grant_insert()")
    op.drop_index("ix_r7_owner_grant_expiry", table_name="r7_owner_recovery_grants")
    op.drop_index("ix_r7_owner_grant_owner_created", table_name="r7_owner_recovery_grants")
    op.drop_table("r7_owner_recovery_grants")
    op.execute(
        "DROP FUNCTION IF EXISTS r7_owner_grant_fingerprint(uuid, text, bytea, bytea, bytea, text, jsonb, jsonb, jsonb, integer, boolean)"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS r7_comp_authorization_fingerprint(uuid, text, bytea, bytea, bytea, bytea, uuid, uuid, uuid, integer, integer)"
    )
    op.execute("DROP FUNCTION IF EXISTS r7_comp_target_manifest(uuid, text)")
    op.execute("DROP FUNCTION IF EXISTS r7_comp_ownership_fingerprint(uuid, uuid, text, text)")
    op.execute(
        "DROP FUNCTION IF EXISTS r7_comp_target_fingerprint(uuid, uuid, uuid, integer, text, text, bytea, bigint, text)"
    )
    op.execute("DROP FUNCTION IF EXISTS r7_delimited_sha256(text[])")
    op.drop_constraint("ck_r7_rollback_closeout_shape", "r7_rollback_events", type_="check")
    op.drop_constraint("ck_r7_rollback_target_count", "r7_rollback_events", type_="check")
    op.drop_constraint("ck_r7_rollback_not_self_resume", "r7_rollback_events", type_="check")
    op.drop_constraint("uq_r7_rollback_resume", "r7_rollback_events", type_="unique")
    op.drop_constraint("fk_r7_rollback_resume", "r7_rollback_events", type_="foreignkey")
    op.drop_column("r7_rollback_events", "target_count")
    op.drop_column("r7_rollback_events", "chain_attempt_limit")
    op.drop_column("r7_rollback_events", "chain_attempt_offset")
    op.drop_column("r7_rollback_events", "chain_id")
    op.drop_column("r7_rollback_events", "processor_compatibility_fingerprint")
    op.drop_column("r7_rollback_events", "subject_facts_fingerprint")
    op.drop_column("r7_rollback_events", "resumes_rollback_event_id")
    op.drop_constraint("ck_r7_cleanup_closeout_shape", "r7_cleanup_events", type_="check")
    op.drop_constraint("ck_r7_cleanup_not_self_resume", "r7_cleanup_events", type_="check")
    op.drop_constraint("uq_r7_cleanup_resume", "r7_cleanup_events", type_="unique")
    op.drop_constraint("fk_r7_cleanup_resume", "r7_cleanup_events", type_="foreignkey")
    op.drop_column("r7_cleanup_events", "resumes_cleanup_event_id")
    op.drop_column("r7_cleanup_events", "chain_attempt_limit")
    op.drop_column("r7_cleanup_events", "chain_attempt_offset")
    op.drop_column("r7_cleanup_events", "chain_id")
    op.drop_column("r7_cleanup_events", "processor_compatibility_fingerprint")
    op.drop_column("r7_cleanup_events", "subject_facts_fingerprint")
