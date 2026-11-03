"""Close R7E public-attribution and factual-QA completeness boundaries.

Revision ID: 20261103_0075
Revises: 20261103_0074
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261103_0075"
down_revision: str | Sequence[str] | None = "20261103_0074"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_REGISTRATION_SHAPE_V2 = """
(
    operation_version = 'r7b-foundation-v1'
    AND subject_identity_version_id IS NULL
    AND generation_packet_id IS NULL
    AND render_attempt_id IS NULL
    AND expected_byte_size IS NULL
    AND expected_media_type IS NULL
    AND content_kind IS NULL
    AND prototype_granularity IS NULL
    AND temporary_receipt_fingerprint IS NULL
    AND temporary_storage_key IS NULL
    AND intended_quarantine_storage_key IS NULL
    AND intended_catalogue_media_id IS NULL
    AND intended_processing_job_id IS NULL
    AND attribution_projection_version IS NULL
    AND attribution_projection_fingerprint IS NULL
    AND attribution_required IS NULL
    AND public_attribution IS NULL
) OR (
    operation_version = 'r7c-registration-v1'
    AND subject_identity_version_id IS NOT NULL
    AND generation_packet_id IS NOT NULL
    AND render_attempt_id IS NOT NULL
    AND expected_byte_size > 0
    AND expected_media_type IN ('image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif')
    AND content_kind IN ('photograph', 'prototype_illustration')
    AND ((content_kind = 'photograph' AND prototype_granularity IS NULL)
         OR (content_kind = 'prototype_illustration'
             AND prototype_granularity IN
                 ('exact_modification', 'base_vehicle', 'vehicle_family')))
    AND temporary_receipt_fingerprint IS NOT NULL
    AND temporary_storage_key IS NOT NULL
    AND intended_quarantine_storage_key IS NOT NULL
    AND intended_catalogue_media_id IS NOT NULL
    AND intended_processing_job_id IS NOT NULL
    AND attribution_projection_version IS NULL
    AND attribution_projection_fingerprint IS NULL
    AND attribution_required IS NULL
    AND public_attribution IS NULL
) OR (
    operation_version = 'r7c-registration-v2'
    AND subject_identity_version_id IS NOT NULL
    AND generation_packet_id IS NOT NULL
    AND render_attempt_id IS NOT NULL
    AND expected_byte_size > 0
    AND expected_media_type IN ('image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif')
    AND content_kind = 'prototype_illustration'
    AND prototype_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')
    AND temporary_receipt_fingerprint IS NOT NULL
    AND temporary_storage_key IS NOT NULL
    AND intended_quarantine_storage_key IS NOT NULL
    AND intended_catalogue_media_id IS NOT NULL
    AND intended_processing_job_id IS NOT NULL
    AND attribution_projection_version = 'r7-public-attribution-v1'
    AND attribution_projection_fingerprint IS NOT NULL
    AND attribution_required IS NOT NULL
    AND ((attribution_required AND public_attribution IS NOT NULL
          AND char_length(btrim(public_attribution)) > 0)
         OR (NOT attribution_required AND public_attribution IS NULL))
)
"""

_REGISTRATION_SHAPE_V1 = """
(operation_version = 'r7b-foundation-v1' AND
 subject_identity_version_id IS NULL AND generation_packet_id IS NULL AND
 render_attempt_id IS NULL AND expected_byte_size IS NULL AND
 expected_media_type IS NULL AND content_kind IS NULL AND
 prototype_granularity IS NULL AND temporary_receipt_fingerprint IS NULL AND
 temporary_storage_key IS NULL AND intended_quarantine_storage_key IS NULL AND
 intended_catalogue_media_id IS NULL AND intended_processing_job_id IS NULL) OR
(operation_version = 'r7c-registration-v1' AND
 subject_identity_version_id IS NOT NULL AND generation_packet_id IS NOT NULL AND
 render_attempt_id IS NOT NULL AND expected_byte_size > 0 AND
 expected_media_type IN ('image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif') AND
 content_kind IN ('photograph', 'prototype_illustration') AND
 ((content_kind = 'photograph' AND prototype_granularity IS NULL) OR
  (content_kind = 'prototype_illustration' AND prototype_granularity IN
   ('exact_modification', 'base_vehicle', 'vehicle_family'))) AND
 temporary_receipt_fingerprint IS NOT NULL AND temporary_storage_key IS NOT NULL AND
 intended_quarantine_storage_key IS NOT NULL AND
 intended_catalogue_media_id IS NOT NULL AND intended_processing_job_id IS NOT NULL)
"""

_STAGE_FUNCTION_V2 = """
CREATE OR REPLACE FUNCTION r7_validate_registration_stage_insert() RETURNS trigger AS $$
DECLARE
    registration record;
    actor record;
BEGIN
    SELECT * INTO registration
      FROM r7_candidate_registration_operations
     WHERE id = NEW.candidate_registration_id AND job_id = NEW.job_id;
    IF NOT FOUND OR registration.operation_version NOT IN
       ('r7c-registration-v1', 'r7c-registration-v2') THEN
        RAISE EXCEPTION 'R7 registration stage lineage is invalid' USING ERRCODE = '23514';
    END IF;
    SELECT actor_kind, authority_kind, non_user_identity, operation_kind
      INTO actor FROM r7_operation_actors WHERE id = NEW.created_by_actor_id;
    IF NOT FOUND OR actor.actor_kind <> 'service'
       OR actor.authority_kind <> 'bounded_service'
       OR actor.non_user_identity <> 'r7-orchestrator'
       OR actor.operation_kind <> 'candidate_registration_transition' THEN
        RAISE EXCEPTION 'R7 registration stage actor is invalid' USING ERRCODE = '23514';
    END IF;
    IF NEW.catalogue_media_id IS NOT NULL AND (
        NEW.catalogue_media_id IS DISTINCT FROM registration.intended_catalogue_media_id
        OR NOT EXISTS (
            SELECT 1 FROM catalogue_media m
             WHERE m.id = NEW.catalogue_media_id
               AND m.catalogue_item_id = registration.catalogue_item_id
        )
    ) THEN
        RAISE EXCEPTION 'R7 registration media stage is invalid' USING ERRCODE = '23514';
    END IF;
    IF NEW.processing_job_id IS NOT NULL AND (
        NEW.processing_job_id IS DISTINCT FROM registration.intended_processing_job_id
        OR NOT EXISTS (
            SELECT 1 FROM background_jobs j
             WHERE j.id = NEW.processing_job_id AND j.kind = 'process_catalogue_media'
        )
    ) THEN
        RAISE EXCEPTION 'R7 registration processing stage is invalid' USING ERRCODE = '23514';
    END IF;
    IF NEW.event_type = 'registered' AND registration.state <> 'registered' THEN
        RAISE EXCEPTION 'R7 registered stage requires registered operation'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""

_STAGE_FUNCTION_V1 = _STAGE_FUNCTION_V2.replace(
    "registration.operation_version NOT IN\n       ('r7c-registration-v1', 'r7c-registration-v2')",
    "registration.operation_version <> 'r7c-registration-v1'",
)

_DOWNSTREAM_FUNCTION_V2 = """
CREATE OR REPLACE FUNCTION r7e_validate_downstream_transition() RETURNS trigger AS $$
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
                  AND factual.ruleset_version = 'r7-factual-visual-qa-v2'
                  AND r7e1_factual_rubric_is_complete(factual.findings_json, factual.outcome)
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
            RAISE EXCEPTION 'R7E current QA evidence is not eligible' USING ERRCODE = '55000';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""

_DOWNSTREAM_FUNCTION_V1 = _DOWNSTREAM_FUNCTION_V2.replace(
    "                  AND factual.ruleset_version = 'r7-factual-visual-qa-v2'\n"
    "                  AND r7e1_factual_rubric_is_complete(factual.findings_json, factual.outcome)\n",
    "",
)


def upgrade() -> None:
    for name, type_ in (
        ("attribution_projection_version", sa.String(length=80)),
        ("attribution_projection_fingerprint", sa.LargeBinary(length=32)),
        ("attribution_required", sa.Boolean()),
        ("public_attribution", sa.String(length=1000)),
    ):
        op.add_column(
            "r7_candidate_registration_operations",
            sa.Column(name, type_, nullable=True),
        )
    op.create_check_constraint(
        "ck_attribution_projection_fingerprint_sha256",
        "r7_candidate_registration_operations",
        "attribution_projection_fingerprint IS NULL OR "
        "octet_length(attribution_projection_fingerprint) = 32",
    )
    op.drop_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        _REGISTRATION_SHAPE_V2,
    )
    op.drop_index(
        "uq_r7_registration_item_output",
        table_name="r7_candidate_registration_operations",
    )
    op.create_index(
        "uq_r7_registration_item_output",
        "r7_candidate_registration_operations",
        ["catalogue_item_id", "expected_output_checksum"],
        unique=True,
        postgresql_where=sa.text(
            "operation_version IN ('r7c-registration-v1', 'r7c-registration-v2')"
        ),
    )
    op.execute(_STAGE_FUNCTION_V2)

    # Preserve 0074 as the structural predicate and layer the v2 lineage requirement over it.
    op.execute("ALTER FUNCTION r7e_packet_is_eligible(uuid) RENAME TO r7e_packet_is_eligible_v1")
    op.execute(
        """
        CREATE FUNCTION r7e_packet_is_eligible(packet_identity uuid) RETURNS boolean AS $$
            SELECT r7e_packet_is_eligible_v1(packet_identity)
               AND NOT EXISTS (
                   SELECT 1
                     FROM r7_generation_packet_references membership
                     JOIN r7_source_reference_versions source
                       ON source.id = membership.source_reference_version_id
                    WHERE membership.packet_id = packet_identity
                      AND source.schema_version < 2
               )
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7e1_factual_rubric_is_complete(
            findings jsonb,
            aggregate_outcome text
        ) RETURNS boolean AS $$
            SELECT jsonb_typeof(findings) = 'array'
               AND jsonb_array_length(findings) BETWEEN 4 AND 6
               AND NOT EXISTS (
                   SELECT 1 FROM jsonb_array_elements(findings) item
                    WHERE jsonb_typeof(item) <> 'object'
                       OR item ?& ARRAY['code', 'outcome'] IS FALSE
                       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(item) key)
                          NOT IN (ARRAY['code', 'outcome'], ARRAY['code', 'detail', 'outcome'])
                       OR item->>'code' NOT IN (
                           'identity_consistent', 'geometry_consistent', 'colour_consistent',
                           'markings_consistent', 'reference_coverage_incomplete', 'visual_ambiguity'
                       )
                       OR item->>'outcome' NOT IN ('pass', 'fail', 'needs_review')
                       OR ((item ? 'detail') AND (
                           jsonb_typeof(item->'detail') <> 'string'
                           OR char_length(btrim(item->>'detail')) NOT BETWEEN 1 AND 300
                           OR item->>'detail' ~ '[[:cntrl:]]'
                       ))
               )
               AND (
                   SELECT count(*) = count(DISTINCT item->>'code')
                     FROM jsonb_array_elements(findings) item
               )
               AND (SELECT count(*) FROM jsonb_array_elements(findings) item
                     WHERE item->>'code' = 'identity_consistent'
                       AND item->>'outcome' = 'pass') = 1
               AND (SELECT count(*) FROM jsonb_array_elements(findings) item
                     WHERE item->>'code' = 'geometry_consistent'
                       AND item->>'outcome' = 'pass') = 1
               AND (SELECT count(*) FROM jsonb_array_elements(findings) item
                     WHERE item->>'code' = 'colour_consistent'
                       AND item->>'outcome' = 'pass') = 1
               AND (SELECT count(*) FROM jsonb_array_elements(findings) item
                     WHERE item->>'code' = 'markings_consistent'
                       AND item->>'outcome' = 'pass') = 1
               AND NOT EXISTS (
                   SELECT 1 FROM jsonb_array_elements(findings) item
                    WHERE item->>'code' IN ('reference_coverage_incomplete', 'visual_ambiguity')
                      AND item->>'outcome' = 'pass'
               )
               AND aggregate_outcome = CASE
                   WHEN EXISTS (SELECT 1 FROM jsonb_array_elements(findings) item
                                WHERE item->>'code' IN
                                      ('reference_coverage_incomplete', 'visual_ambiguity')
                                  AND item->>'outcome' = 'fail') THEN 'fail'
                   WHEN EXISTS (SELECT 1 FROM jsonb_array_elements(findings) item
                                WHERE item->>'code' IN
                                      ('reference_coverage_incomplete', 'visual_ambiguity')
                                  AND item->>'outcome' = 'needs_review') THEN 'needs_review'
                   ELSE 'pass'
               END
        $$ LANGUAGE sql IMMUTABLE
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7e1_validate_factual_rubric() RETURNS trigger AS $$
        BEGIN
            IF NEW.ruleset_version = 'r7-factual-visual-qa-v2'
               AND NOT r7e1_factual_rubric_is_complete(NEW.findings_json, NEW.outcome) THEN
                RAISE EXCEPTION 'R7E.1 factual QA rubric is incomplete'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_factual_visual_qa_results_02_r7e1_rubric "
        "BEFORE INSERT ON r7_factual_visual_qa_results "
        "FOR EACH ROW EXECUTE FUNCTION r7e1_validate_factual_rubric()"
    )
    op.execute(_DOWNSTREAM_FUNCTION_V2)


def downgrade() -> None:
    op.execute(_DOWNSTREAM_FUNCTION_V1)
    op.execute(
        "DROP TRIGGER IF EXISTS trg_r7_factual_visual_qa_results_02_r7e1_rubric "
        "ON r7_factual_visual_qa_results"
    )
    op.execute("DROP FUNCTION IF EXISTS r7e1_validate_factual_rubric()")
    op.execute("DROP FUNCTION IF EXISTS r7e1_factual_rubric_is_complete(jsonb, text)")
    op.execute("DROP FUNCTION r7e_packet_is_eligible(uuid)")
    op.execute("ALTER FUNCTION r7e_packet_is_eligible_v1(uuid) RENAME TO r7e_packet_is_eligible")
    op.execute(_STAGE_FUNCTION_V1)

    op.drop_index(
        "uq_r7_registration_item_output",
        table_name="r7_candidate_registration_operations",
    )
    op.create_index(
        "uq_r7_registration_item_output",
        "r7_candidate_registration_operations",
        ["catalogue_item_id", "expected_output_checksum"],
        unique=True,
        postgresql_where=sa.text("operation_version = 'r7c-registration-v1'"),
    )
    op.drop_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_r7_registration_operation_shape",
        "r7_candidate_registration_operations",
        _REGISTRATION_SHAPE_V1,
    )
    op.drop_constraint(
        "ck_attribution_projection_fingerprint_sha256",
        "r7_candidate_registration_operations",
        type_="check",
    )
    for column in (
        "public_attribution",
        "attribution_required",
        "attribution_projection_fingerprint",
        "attribution_projection_version",
    ):
        op.drop_column("r7_candidate_registration_operations", column)
