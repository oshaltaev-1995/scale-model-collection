"""Add fail-closed R7 rights, legal-review, and QA evidence.

Revision ID: 20261103_0074
Revises: 20261102_0073
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261103_0074"
down_revision: str | None = "20261102_0073"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "r7_source_reference_versions",
        sa.Column("canonical_source_identifier", sa.String(length=2048), nullable=True),
    )
    op.add_column(
        "r7_source_reference_versions",
        sa.Column("retention_permission_reference", sa.String(length=300), nullable=True),
    )
    op.add_column(
        "r7_source_reference_versions",
        sa.Column("policy_version", sa.String(length=80), nullable=True),
    )
    op.drop_constraint(
        "ck_r7_ref_retained_asset_shape",
        "r7_source_reference_versions",
        type_="check",
    )
    # Existing evidence is deliberately not rewritten. The unvalidated constraint is enforced for
    # every future insert/update while allowing a historical incomplete row to remain fail-closed.
    op.execute(
        """
        ALTER TABLE r7_source_reference_versions
        ADD CONSTRAINT ck_r7_ref_retained_asset_shape CHECK (
            (retained_asset_checksum IS NULL AND NOT retained_asset_allowed
             AND retention_permission_reference IS NULL)
            OR
            (retained_asset_checksum IS NOT NULL AND retained_asset_allowed
             AND retention_permission_reference IS NOT NULL
             AND char_length(btrim(retention_permission_reference)) > 0)
        ) NOT VALID
        """
    )
    op.create_check_constraint(
        "ck_r7_ref_canonical_identifier",
        "r7_source_reference_versions",
        "canonical_source_identifier IS NULL OR "
        "char_length(btrim(canonical_source_identifier)) > 0",
    )
    op.create_check_constraint(
        "ck_r7_ref_policy_version",
        "r7_source_reference_versions",
        "policy_version IS NULL OR char_length(btrim(policy_version)) > 0",
    )

    for name, type_ in (
        ("source_reference_checksum", sa.LargeBinary(length=32)),
        ("policy_version", sa.String(length=80)),
        ("licence_policy_identifier", sa.String(length=120)),
        ("attribution_required", sa.Boolean()),
        ("attribution_text", sa.String(length=1000)),
        ("transformation_use", sa.String(length=32)),
        ("decision_capability", sa.String(length=80)),
    ):
        op.add_column("r7_rights_dispositions", sa.Column(name, type_, nullable=True))
    op.create_check_constraint(
        "ck_source_reference_checksum_sha256",
        "r7_rights_dispositions",
        "source_reference_checksum IS NULL OR octet_length(source_reference_checksum) = 32",
    )
    op.create_check_constraint(
        "ck_r7_rights_policy_version",
        "r7_rights_dispositions",
        "policy_version IS NULL OR char_length(btrim(policy_version)) > 0",
    )
    op.create_check_constraint(
        "ck_r7_rights_licence_policy",
        "r7_rights_dispositions",
        "licence_policy_identifier IS NULL OR char_length(btrim(licence_policy_identifier)) > 0",
    )
    op.create_check_constraint(
        "ck_r7_rights_transformation_use",
        "r7_rights_dispositions",
        "transformation_use IS NULL OR transformation_use IN "
        "('generation_and_transformation', 'verification_only', 'not_permitted', 'unknown')",
    )
    op.create_check_constraint(
        "ck_r7_rights_decision_capability",
        "r7_rights_dispositions",
        "decision_capability IS NULL OR char_length(btrim(decision_capability)) > 0",
    )
    op.create_check_constraint(
        "ck_r7_rights_attribution_text",
        "r7_rights_dispositions",
        "attribution_text IS NULL OR char_length(btrim(attribution_text)) > 0",
    )

    op.create_table(
        "r7_legal_review_cases",
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("subject_identity_version_id", sa.UUID(), nullable=False),
        sa.Column("source_reference_version_id", sa.UUID(), nullable=False),
        sa.Column("rights_disposition_id", sa.UUID(), nullable=False),
        sa.Column("reference_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("rights_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("policy_version", sa.String(length=80), nullable=False),
        sa.Column("issue_codes_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("idempotency_key", sa.UUID(), nullable=False),
        sa.Column("request_fingerprint", sa.LargeBinary(length=32), nullable=False),
        sa.Column("state", sa.String(length=24), nullable=False),
        sa.Column("qualified_assignee_capability", sa.String(length=120), nullable=True),
        sa.Column("resolved_by_actor_id", sa.UUID(), nullable=True),
        sa.Column("resolution_reference", sa.String(length=300), nullable=True),
        sa.Column("superseding_rights_disposition_id", sa.UUID(), nullable=True),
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
        sa.CheckConstraint(
            "jsonb_typeof(issue_codes_json) = 'array' "
            "AND jsonb_array_length(issue_codes_json) BETWEEN 1 AND 20",
            name="ck_r7_legal_review_issue_codes",
        ),
        sa.CheckConstraint("state = 'open'", name="ck_r7_legal_review_open_only"),
        sa.CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_r7_legal_review_policy_version",
        ),
        sa.CheckConstraint(
            "qualified_assignee_capability IS NULL AND resolved_by_actor_id IS NULL "
            "AND resolution_reference IS NULL "
            "AND superseding_rights_disposition_id IS NULL",
            name="ck_r7_legal_review_resolution_disabled",
        ),
        sa.CheckConstraint(
            "octet_length(reference_fingerprint) = 32",
            name="ck_reference_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_request_fingerprint_sha256",
        ),
        sa.CheckConstraint(
            "octet_length(rights_fingerprint) = 32",
            name="ck_rights_fingerprint_sha256",
        ),
        sa.CheckConstraint("schema_version > 0", name="ck_r7_legal_review_schema_version"),
        sa.ForeignKeyConstraint(
            ["created_by_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["job_id"], ["r7_media_recovery_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["resolved_by_actor_id"], ["r7_operation_actors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["rights_disposition_id"], ["r7_rights_dispositions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["source_reference_version_id"],
            ["r7_source_reference_versions.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["subject_identity_version_id"],
            ["r7_subject_identity_versions.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["superseding_rights_disposition_id"],
            ["r7_rights_dispositions.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_r7_legal_review_idempotency"),
        sa.UniqueConstraint(
            "rights_disposition_id",
            "request_fingerprint",
            name="uq_r7_legal_review_rights_request",
        ),
    )
    op.create_index(
        "ix_r7_legal_review_job_state",
        "r7_legal_review_cases",
        ["job_id", "state", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_r7_legal_review_rights_state",
        "r7_legal_review_cases",
        ["rights_disposition_id", "state", "created_at"],
        unique=False,
    )

    op.drop_constraint("uq_r7_technical_qa_run", "r7_technical_qa_results", type_="unique")
    for name, type_ in (
        ("generation_packet_id", sa.UUID()),
        ("packet_checksum", sa.LargeBinary(length=32)),
        ("instruction_checksum", sa.LargeBinary(length=32)),
        ("reference_set_fingerprint", sa.LargeBinary(length=32)),
        ("output_constraints_fingerprint", sa.LargeBinary(length=32)),
        ("byte_size", sa.BigInteger()),
        ("media_type", sa.String(length=100)),
        ("width", sa.Integer()),
        ("height", sa.Integer()),
        ("policy_version", sa.String(length=80)),
        ("run_number", sa.Integer()),
    ):
        op.add_column("r7_technical_qa_results", sa.Column(name, type_, nullable=True))
    op.create_foreign_key(
        "fk_r7_technical_qa_packet",
        "r7_technical_qa_results",
        "r7_generation_packets",
        ["generation_packet_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    for column in (
        "packet_checksum",
        "instruction_checksum",
        "reference_set_fingerprint",
        "output_constraints_fingerprint",
    ):
        op.create_check_constraint(
            f"ck_{column}_sha256",
            "r7_technical_qa_results",
            f"{column} IS NULL OR octet_length({column}) = 32",
        )
    op.create_check_constraint(
        "ck_r7_technical_qa_run_number",
        "r7_technical_qa_results",
        "run_number IS NULL OR run_number > 0",
    )
    op.create_unique_constraint(
        "uq_r7_technical_qa_run",
        "r7_technical_qa_results",
        ["external_result_id", "ruleset_version", "run_number"],
    )

    op.drop_constraint("uq_r7_factual_qa_run", "r7_factual_visual_qa_results", type_="unique")
    for name, type_ in (
        ("instruction_checksum", sa.LargeBinary(length=32)),
        ("reference_set_fingerprint", sa.LargeBinary(length=32)),
        ("tool_version", sa.String(length=100)),
        ("policy_version", sa.String(length=80)),
        ("evidence_mode", sa.String(length=40)),
        ("operator_evidence_reference", sa.String(length=300)),
        ("run_number", sa.Integer()),
    ):
        op.add_column("r7_factual_visual_qa_results", sa.Column(name, type_, nullable=True))
    for column in ("instruction_checksum", "reference_set_fingerprint"):
        op.create_check_constraint(
            f"ck_{column}_sha256",
            "r7_factual_visual_qa_results",
            f"{column} IS NULL OR octet_length({column}) = 32",
        )
    op.create_check_constraint(
        "ck_r7_factual_qa_run_number",
        "r7_factual_visual_qa_results",
        "run_number IS NULL OR run_number > 0",
    )
    op.create_check_constraint(
        "ck_r7_factual_qa_evidence_mode",
        "r7_factual_visual_qa_results",
        "evidence_mode IS NULL OR evidence_mode IN "
        "('deterministic_test_stub', 'protected_operator_evidence')",
    )
    op.create_unique_constraint(
        "uq_r7_factual_qa_run",
        "r7_factual_visual_qa_results",
        ["external_result_id", "ruleset_version", "model_version", "run_number"],
    )

    op.execute(
        """
        CREATE FUNCTION r7e_packet_is_eligible(packet_identity uuid) RETURNS boolean AS $$
            SELECT EXISTS (
                SELECT 1
                  FROM r7_generation_packets p
                  JOIN r7_subject_identity_versions s
                    ON s.id = p.subject_identity_version_id AND s.job_id = p.job_id
                  JOIN r7_media_recovery_jobs job ON job.id = p.job_id
                  JOIN users owner ON owner.id = job.authorized_owner_user_id
                 WHERE p.id = packet_identity
                   AND owner.status = 'active'
                   AND owner.is_owner_admin
                   AND p.assembly_state = 'sealed'
                   AND p.reference_set_fingerprint = r7_packet_reference_fingerprint(p.id)
                   AND EXISTS (
                       SELECT 1 FROM r7_operation_actors seal_actor
                        WHERE seal_actor.id = p.sealed_by_actor_id
                          AND seal_actor.actor_kind = 'user'
                          AND seal_actor.authority_kind = 'owner'
                          AND seal_actor.operation_kind = 'packet_record'
                          AND seal_actor.user_id = job.authorized_owner_user_id
                   )
                   AND NOT EXISTS (
                       SELECT 1 FROM r7_generation_packets newer
                        WHERE newer.supersedes_id = p.id
                   )
                   AND NOT EXISTS (
                       SELECT 1 FROM r7_subject_identity_versions newer
                        WHERE newer.supersedes_id = s.id
                   )
                   AND EXISTS (
                       SELECT 1 FROM r7_generation_packet_references membership
                        WHERE membership.packet_id = p.id
                   )
                   AND NOT EXISTS (
                       SELECT 1
                         FROM r7_generation_packet_references membership
                         JOIN r7_source_reference_versions source
                           ON source.id = membership.source_reference_version_id
                         JOIN r7_rights_dispositions rights
                           ON rights.id = membership.rights_disposition_id
                          AND rights.source_reference_version_id = source.id
                        WHERE membership.packet_id = p.id
                          AND (
                              source.job_id <> p.job_id
                              OR source.subject_identity_version_id <> s.id
                              OR source.source_role <> 'generation_input'
                              OR source.policy_version IS DISTINCT FROM 'r7-rights-policy-v1'
                              OR source.canonical_source_identifier IS NULL
                              OR rights.policy_version IS DISTINCT FROM 'r7-rights-policy-v1'
                              OR rights.source_reference_checksum IS DISTINCT FROM
                                 source.reference_record_checksum
                              OR rights.disposition <> 'allowed'
                              OR rights.restrictions_json <> '[]'::jsonb
                              OR rights.licence_policy_identifier NOT IN
                                 ('public-domain', 'cc0-1.0', 'cc-by-4.0')
                              OR rights.transformation_use <> 'generation_and_transformation'
                              OR rights.decision_authority <> 'owner'
                              OR rights.decision_capability <> 'owner_engineering_policy_v1'
                              OR rights.decision_authority_user_id IS DISTINCT FROM
                                 job.authorized_owner_user_id
                              OR NOT EXISTS (
                                  SELECT 1 FROM r7_operation_actors rights_actor
                                   WHERE rights_actor.id = rights.created_by_actor_id
                                     AND rights_actor.actor_kind = 'user'
                                     AND rights_actor.authority_kind = 'owner'
                                     AND rights_actor.operation_kind =
                                         'rights_disposition_record'
                                     AND rights_actor.user_id = job.authorized_owner_user_id
                              )
                              OR rights.attribution_required IS NULL
                              OR (
                                  rights.licence_policy_identifier = 'cc-by-4.0'
                                  AND (
                                      NOT rights.attribution_required
                                      OR rights.attribution_text IS NULL
                                      OR char_length(btrim(rights.attribution_text)) = 0
                                  )
                              )
                              OR (
                                  rights.licence_policy_identifier IN ('public-domain', 'cc0-1.0')
                                  AND rights.attribution_required
                              )
                              OR EXISTS (
                                  SELECT 1 FROM r7_source_reference_versions newer_source
                                   WHERE newer_source.supersedes_id = source.id
                              )
                              OR EXISTS (
                                  SELECT 1 FROM r7_rights_dispositions newer_rights
                                   WHERE newer_rights.supersedes_id = rights.id
                              )
                              OR EXISTS (
                                  SELECT 1 FROM r7_legal_review_cases legal_case
                                   WHERE legal_case.rights_disposition_id = rights.id
                                     AND legal_case.source_reference_version_id = source.id
                                     AND legal_case.reference_fingerprint =
                                         source.reference_record_checksum
                                     AND legal_case.rights_fingerprint =
                                         rights.disposition_fingerprint
                                     AND legal_case.state = 'open'
                              )
                          )
                   )
            )
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7e_validate_evidence_shape() RETURNS trigger AS $$
        DECLARE
            issue_code text;
        BEGIN
            IF TG_TABLE_NAME = 'r7_source_reference_versions'
               AND NEW.policy_version IS NOT NULL THEN
                IF NEW.policy_version <> 'r7-rights-policy-v1'
                   OR NEW.canonical_source_identifier IS NULL
                   OR char_length(btrim(NEW.canonical_source_identifier)) = 0
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_media_recovery_jobs job
                         JOIN r7_operation_actors actor
                           ON actor.id = NEW.created_by_actor_id
                         JOIN users owner ON owner.id = actor.user_id
                        WHERE job.id = NEW.job_id
                          AND actor.actor_kind = 'user'
                          AND actor.authority_kind = 'owner'
                          AND actor.operation_kind = 'source_reference_record'
                          AND actor.user_id = job.authorized_owner_user_id
                          AND owner.status = 'active'
                          AND owner.is_owner_admin
                   ) THEN
                    RAISE EXCEPTION 'R7E canonical source evidence is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF TG_TABLE_NAME = 'r7_rights_dispositions'
               AND NEW.policy_version IS NOT NULL THEN
                IF NEW.policy_version <> 'r7-rights-policy-v1'
                   OR NEW.source_reference_checksum IS NULL
                   OR NOT EXISTS (
                       SELECT 1 FROM r7_source_reference_versions source
                        WHERE source.id = NEW.source_reference_version_id
                          AND source.reference_record_checksum = NEW.source_reference_checksum
                   )
                   OR NEW.decision_authority <> 'owner'
                   OR NEW.decision_capability <> 'owner_engineering_policy_v1'
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_source_reference_versions source
                         JOIN r7_media_recovery_jobs job ON job.id = source.job_id
                         JOIN r7_operation_actors actor
                           ON actor.id = NEW.created_by_actor_id
                         JOIN users owner ON owner.id = actor.user_id
                        WHERE source.id = NEW.source_reference_version_id
                          AND NEW.decision_authority_user_id = job.authorized_owner_user_id
                          AND actor.actor_kind = 'user'
                          AND actor.authority_kind = 'owner'
                          AND actor.operation_kind = 'rights_disposition_record'
                          AND actor.user_id = job.authorized_owner_user_id
                          AND owner.status = 'active'
                          AND owner.is_owner_admin
                   ) THEN
                    RAISE EXCEPTION 'R7E rights evidence is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF TG_TABLE_NAME = 'r7_technical_qa_results'
               AND NEW.policy_version IS NOT NULL THEN
                IF NEW.policy_version <> 'r7-rights-policy-v1'
                   OR NEW.generation_packet_id IS NULL
                   OR NEW.packet_checksum IS NULL
                   OR NEW.instruction_checksum IS NULL
                   OR NEW.reference_set_fingerprint IS NULL
                   OR NEW.output_constraints_fingerprint IS NULL
                   OR NEW.byte_size IS NULL OR NEW.byte_size <= 0
                   OR NEW.media_type IS NULL
                   OR NEW.width IS NULL OR NEW.width <= 0
                   OR NEW.height IS NULL OR NEW.height <= 0
                   OR NEW.run_number IS NULL OR NEW.run_number <= 0
                   OR NOT EXISTS (
                       SELECT 1 FROM r7_operation_actors actor
                        WHERE actor.id = NEW.created_by_actor_id
                          AND actor.actor_kind = 'worker'
                          AND actor.authority_kind = 'bounded_worker'
                          AND actor.operation_kind = 'technical_qa_record'
                          AND actor.non_user_identity = 'r7-ingress-worker'
                          AND actor.user_id IS NULL
                   )
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_external_result_receipts result
                         JOIN r7_render_attempts attempt ON attempt.id = result.attempt_id
                         JOIN r7_generation_packets packet
                           ON packet.id = attempt.generation_packet_id
                        WHERE result.id = NEW.external_result_id
                          AND result.job_id = NEW.job_id
                          AND packet.id = NEW.generation_packet_id
                          AND result.output_checksum = NEW.result_checksum
                          AND result.byte_size = NEW.byte_size
                          AND result.media_type = NEW.media_type
                          AND result.width = NEW.width
                          AND result.height = NEW.height
                          AND packet.packet_checksum = NEW.packet_checksum
                          AND packet.instruction_checksum = NEW.instruction_checksum
                          AND packet.reference_set_fingerprint = NEW.reference_set_fingerprint
                          AND result.byte_size <=
                              (packet.packet_json #>> '{output_constraints,max_bytes}')::bigint
                          AND result.width <=
                              (packet.packet_json #>> '{output_constraints,max_width}')::integer
                          AND result.height <=
                              (packet.packet_json #>> '{output_constraints,max_height}')::integer
                          AND EXISTS (
                              SELECT 1
                                FROM jsonb_array_elements_text(
                                    packet.packet_json #>
                                    '{output_constraints,allowed_media_types}'
                                ) allowed(media_type)
                               WHERE allowed.media_type = result.media_type
                          )
                   ) THEN
                    RAISE EXCEPTION 'R7E technical QA evidence is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF TG_TABLE_NAME = 'r7_factual_visual_qa_results'
               AND NEW.policy_version IS NOT NULL THEN
                IF NEW.policy_version <> 'r7-rights-policy-v1'
                   OR NEW.instruction_checksum IS NULL
                   OR NEW.reference_set_fingerprint IS NULL
                   OR NEW.tool_version IS NULL
                   OR NEW.evidence_mode IS NULL
                   OR NEW.run_number IS NULL OR NEW.run_number <= 0
                   OR (NEW.evidence_mode = 'protected_operator_evidence'
                       AND NEW.operator_evidence_reference IS NULL)
                   OR (NEW.evidence_mode = 'deterministic_test_stub'
                       AND NEW.operator_evidence_reference IS NOT NULL)
                   OR NOT EXISTS (
                       SELECT 1 FROM r7_operation_actors actor
                        WHERE actor.id = NEW.created_by_actor_id
                          AND actor.actor_kind = 'worker'
                          AND actor.authority_kind = 'bounded_worker'
                          AND actor.operation_kind = 'factual_qa_record'
                          AND actor.non_user_identity = 'r7-ingress-worker'
                          AND actor.user_id IS NULL
                   )
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_generation_packets packet
                         JOIN r7_subject_identity_versions subject
                           ON subject.id = NEW.subject_identity_version_id
                          AND subject.id = packet.subject_identity_version_id
                          AND subject.job_id = packet.job_id
                         JOIN r7_external_result_receipts result
                           ON result.id = NEW.external_result_id
                          AND result.job_id = packet.job_id
                        WHERE packet.id = NEW.generation_packet_id
                          AND packet.job_id = NEW.job_id
                          AND subject.identity_fingerprint = NEW.subject_fingerprint
                          AND packet.packet_checksum = NEW.packet_checksum
                          AND packet.instruction_checksum = NEW.instruction_checksum
                          AND packet.reference_set_fingerprint = NEW.reference_set_fingerprint
                          AND result.output_checksum = NEW.result_checksum
                   ) THEN
                    RAISE EXCEPTION 'R7E factual QA evidence is invalid'
                        USING ERRCODE = '23514';
                END IF;
            ELSIF TG_TABLE_NAME = 'r7_legal_review_cases' THEN
                IF NEW.policy_version <> 'r7-rights-policy-v1'
                   OR NEW.state <> 'open'
                   OR EXISTS (
                       SELECT 1 FROM jsonb_array_elements_text(NEW.issue_codes_json) value
                        WHERE value !~ '^[a-z0-9_]{1,80}$'
                   )
                   OR (SELECT count(*) FROM jsonb_array_elements_text(NEW.issue_codes_json)) <>
                      (SELECT count(DISTINCT value)
                         FROM jsonb_array_elements_text(NEW.issue_codes_json) value)
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_media_recovery_jobs job
                         JOIN r7_subject_identity_versions subject
                           ON subject.id = NEW.subject_identity_version_id
                          AND subject.job_id = job.id
                         JOIN r7_source_reference_versions source
                           ON source.id = NEW.source_reference_version_id
                          AND source.job_id = job.id
                          AND source.subject_identity_version_id = subject.id
                         JOIN r7_rights_dispositions rights
                           ON rights.id = NEW.rights_disposition_id
                          AND rights.source_reference_version_id = source.id
                         JOIN r7_operation_actors actor
                           ON actor.id = NEW.created_by_actor_id
                         JOIN users owner
                           ON owner.id = actor.user_id
                        WHERE job.id = NEW.job_id
                          AND source.reference_record_checksum = NEW.reference_fingerprint
                          AND rights.disposition_fingerprint = NEW.rights_fingerprint
                          AND actor.actor_kind = 'user'
                          AND actor.authority_kind = 'owner'
                          AND actor.operation_kind = 'rights_disposition_record'
                          AND actor.user_id = job.authorized_owner_user_id
                          AND owner.status = 'active'
                          AND owner.is_owner_admin
                   ) THEN
                    RAISE EXCEPTION 'R7E legal-review evidence is invalid'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table_name in (
        "r7_source_reference_versions",
        "r7_rights_dispositions",
        "r7_technical_qa_results",
        "r7_factual_visual_qa_results",
        "r7_legal_review_cases",
    ):
        op.execute(
            f"CREATE TRIGGER trg_{table_name}_01_r7e_shape "
            f"BEFORE INSERT ON {table_name} "
            "FOR EACH ROW EXECUTE FUNCTION r7e_validate_evidence_shape()"
        )

    op.execute(
        """
        CREATE FUNCTION r7e_validate_downstream_transition() RETURNS trigger AS $$
        DECLARE
            packet_identity uuid;
        BEGIN
            IF TG_TABLE_NAME = 'r7_render_handoffs'
               AND OLD.state = 'prepared' AND NEW.state = 'dispatched' THEN
                packet_identity := NEW.generation_packet_id;
                IF NOT r7e_packet_is_eligible(packet_identity) THEN
                    RAISE EXCEPTION 'R7E rights/provenance evidence is not eligible'
                        USING ERRCODE = '55000';
                END IF;
            ELSIF TG_TABLE_NAME = 'r7_render_attempts'
               AND OLD.state = 'qa_pending' AND NEW.state = 'completed' THEN
                packet_identity := NEW.generation_packet_id;
                IF NOT r7e_packet_is_eligible(packet_identity)
                   OR NOT EXISTS (
                       SELECT 1
                         FROM r7_external_result_receipts result
                         JOIN r7_technical_qa_results technical
                           ON technical.external_result_id = result.id
                          AND technical.job_id = result.job_id
                         JOIN r7_factual_visual_qa_results factual
                           ON factual.external_result_id = result.id
                          AND factual.job_id = result.job_id
                        WHERE result.attempt_id = NEW.id
                          AND result.job_id = NEW.job_id
                          AND result.state = 'accepted_for_qa'
                          AND technical.outcome = 'pass'
                          AND technical.policy_version = 'r7-rights-policy-v1'
                          AND technical.generation_packet_id = packet_identity
                          AND factual.outcome = 'pass'
                          AND factual.policy_version = 'r7-rights-policy-v1'
                          AND factual.generation_packet_id = packet_identity
                          AND technical.result_checksum = result.output_checksum
                          AND factual.result_checksum = result.output_checksum
                          AND NOT EXISTS (
                              SELECT 1 FROM r7_technical_qa_results newer
                               WHERE newer.supersedes_id = technical.id
                          )
                          AND NOT EXISTS (
                              SELECT 1 FROM r7_factual_visual_qa_results newer
                               WHERE newer.supersedes_id = factual.id
                          )
                   ) THEN
                    RAISE EXCEPTION 'R7E current QA evidence is not eligible'
                        USING ERRCODE = '55000';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table_name in ("r7_render_handoffs", "r7_render_attempts"):
        op.execute(
            f"CREATE TRIGGER trg_{table_name}_01_r7e_downstream "
            f"BEFORE UPDATE ON {table_name} "
            "FOR EACH ROW EXECUTE FUNCTION r7e_validate_downstream_transition()"
        )

    op.execute(
        "CREATE TRIGGER trg_r7_legal_review_cases_immutable "
        "BEFORE UPDATE ON r7_legal_review_cases "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_immutable_mutation()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_legal_review_cases_durable_delete "
        "BEFORE DELETE ON r7_legal_review_cases "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_durable_delete()"
    )
    op.execute(
        "CREATE TRIGGER trg_r7_legal_review_cases_zero_identity "
        "BEFORE INSERT OR UPDATE ON r7_legal_review_cases "
        "FOR EACH ROW EXECUTE FUNCTION r7_reject_zero_uuid_identity()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_legal_review_cases_zero_identity ON r7_legal_review_cases"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_legal_review_cases_durable_delete ON r7_legal_review_cases"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_legal_review_cases_immutable ON r7_legal_review_cases"
    )
    for table_name in ("r7_render_attempts", "r7_render_handoffs"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_01_r7e_downstream ON {table_name}")
    op.execute("DROP FUNCTION IF EXISTS r7e_validate_downstream_transition()")
    for table_name in (
        "r7_legal_review_cases",
        "r7_factual_visual_qa_results",
        "r7_technical_qa_results",
        "r7_rights_dispositions",
        "r7_source_reference_versions",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_01_r7e_shape ON {table_name}")
    op.execute("DROP FUNCTION IF EXISTS r7e_validate_evidence_shape()")
    op.execute("DROP FUNCTION IF EXISTS r7e_packet_is_eligible(uuid)")

    op.drop_constraint("uq_r7_factual_qa_run", "r7_factual_visual_qa_results", type_="unique")
    op.create_unique_constraint(
        "uq_r7_factual_qa_run",
        "r7_factual_visual_qa_results",
        ["external_result_id", "ruleset_version", "model_version"],
    )
    op.drop_constraint(
        "ck_r7_factual_qa_evidence_mode", "r7_factual_visual_qa_results", type_="check"
    )
    op.drop_constraint("ck_r7_factual_qa_run_number", "r7_factual_visual_qa_results", type_="check")
    for column in ("reference_set_fingerprint", "instruction_checksum"):
        op.drop_constraint(f"ck_{column}_sha256", "r7_factual_visual_qa_results", type_="check")
    for column in (
        "run_number",
        "operator_evidence_reference",
        "evidence_mode",
        "policy_version",
        "tool_version",
        "reference_set_fingerprint",
        "instruction_checksum",
    ):
        op.drop_column("r7_factual_visual_qa_results", column)

    op.drop_constraint("uq_r7_technical_qa_run", "r7_technical_qa_results", type_="unique")
    op.create_unique_constraint(
        "uq_r7_technical_qa_run",
        "r7_technical_qa_results",
        ["external_result_id", "ruleset_version"],
    )
    op.drop_constraint("ck_r7_technical_qa_run_number", "r7_technical_qa_results", type_="check")
    for column in (
        "output_constraints_fingerprint",
        "reference_set_fingerprint",
        "instruction_checksum",
        "packet_checksum",
    ):
        op.drop_constraint(f"ck_{column}_sha256", "r7_technical_qa_results", type_="check")
    op.drop_constraint("fk_r7_technical_qa_packet", "r7_technical_qa_results", type_="foreignkey")
    for column in (
        "run_number",
        "policy_version",
        "height",
        "width",
        "media_type",
        "byte_size",
        "output_constraints_fingerprint",
        "reference_set_fingerprint",
        "instruction_checksum",
        "packet_checksum",
        "generation_packet_id",
    ):
        op.drop_column("r7_technical_qa_results", column)

    op.drop_index("ix_r7_legal_review_rights_state", table_name="r7_legal_review_cases")
    op.drop_index("ix_r7_legal_review_job_state", table_name="r7_legal_review_cases")
    op.drop_table("r7_legal_review_cases")

    for constraint in (
        "ck_r7_rights_attribution_text",
        "ck_r7_rights_decision_capability",
        "ck_r7_rights_transformation_use",
        "ck_r7_rights_licence_policy",
        "ck_r7_rights_policy_version",
        "ck_source_reference_checksum_sha256",
    ):
        op.drop_constraint(constraint, "r7_rights_dispositions", type_="check")
    for column in (
        "decision_capability",
        "transformation_use",
        "attribution_text",
        "attribution_required",
        "licence_policy_identifier",
        "policy_version",
        "source_reference_checksum",
    ):
        op.drop_column("r7_rights_dispositions", column)

    op.drop_constraint("ck_r7_ref_policy_version", "r7_source_reference_versions", type_="check")
    op.drop_constraint(
        "ck_r7_ref_canonical_identifier", "r7_source_reference_versions", type_="check"
    )
    op.drop_constraint(
        "ck_r7_ref_retained_asset_shape", "r7_source_reference_versions", type_="check"
    )
    op.create_check_constraint(
        "ck_r7_ref_retained_asset_shape",
        "r7_source_reference_versions",
        "(retained_asset_checksum IS NULL AND NOT retained_asset_allowed) OR "
        "(retained_asset_checksum IS NOT NULL AND retained_asset_allowed)",
    )
    for column in (
        "policy_version",
        "retention_permission_reference",
        "canonical_source_identifier",
    ):
        op.drop_column("r7_source_reference_versions", column)
