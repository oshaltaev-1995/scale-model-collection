"""Add explicit versioned R7 packet evidence modes.

Revision ID: 20261108_0077
Revises: 20261103_0076
Create Date: 2026-11-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261108_0077"
down_revision: str | None = "20261103_0076"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_EVIDENCE_SHAPE = """
(
    evidence_mode = 'licensed_visual_conditioning'
    AND platform_reference_pixels_supplied
    AND NOT owner_external_reference_use_declared
    AND factual_dossier_schema_version IS NULL
    AND factual_dossier_fingerprint IS NULL
    AND factual_dossier_json IS NULL
    AND owner_reference_attestation_version IS NULL
    AND owner_reference_attestation_fingerprint IS NULL
    AND owner_reference_attestation_json IS NULL
) OR (
    evidence_mode = 'research_grounded_text_only'
    AND NOT platform_reference_pixels_supplied
    AND NOT owner_external_reference_use_declared
    AND factual_dossier_schema_version = 1
    AND factual_dossier_fingerprint IS NOT NULL
    AND factual_dossier_json IS NOT NULL
    AND owner_reference_attestation_version IS NULL
    AND owner_reference_attestation_fingerprint IS NULL
    AND owner_reference_attestation_json IS NULL
) OR (
    evidence_mode = 'owner_guided_visual_reconstruction'
    AND NOT platform_reference_pixels_supplied
    AND owner_external_reference_use_declared
    AND factual_dossier_schema_version = 1
    AND factual_dossier_fingerprint IS NOT NULL
    AND factual_dossier_json IS NOT NULL
    AND owner_reference_attestation_version = 1
    AND owner_reference_attestation_fingerprint IS NOT NULL
    AND owner_reference_attestation_json IS NOT NULL
)
"""


def _create_evidence_functions() -> None:
    op.execute(
        r"""
        CREATE FUNCTION r7h1_json_string(value text) RETURNS text AS $$
        DECLARE
            result text := '"';
            character text;
            codepoint integer;
            high_surrogate integer;
            low_surrogate integer;
        BEGIN
            IF value IS NULL THEN RETURN 'null'; END IF;
            FOR position IN 1..char_length(value) LOOP
                character := substr(value, position, 1);
                codepoint := ascii(character);
                CASE codepoint
                    WHEN 8 THEN result := result || E'\\b';
                    WHEN 9 THEN result := result || E'\\t';
                    WHEN 10 THEN result := result || E'\\n';
                    WHEN 12 THEN result := result || E'\\f';
                    WHEN 13 THEN result := result || E'\\r';
                    WHEN 34 THEN result := result || E'\\"';
                    WHEN 92 THEN result := result || E'\\\\';
                    ELSE
                        IF codepoint < 32 OR codepoint >= 127 THEN
                            IF codepoint <= 65535 THEN
                                result := result || '\u' || lpad(lower(to_hex(codepoint)), 4, '0');
                            ELSE
                                codepoint := codepoint - 65536;
                                high_surrogate := 55296 + (codepoint >> 10);
                                low_surrogate := 56320 + (codepoint & 1023);
                                result := result || '\u'
                                    || lpad(lower(to_hex(high_surrogate)), 4, '0') || '\u'
                                    || lpad(lower(to_hex(low_surrogate)), 4, '0');
                            END IF;
                        ELSE
                            result := result || character;
                        END IF;
                END CASE;
            END LOOP;
            RETURN result || '"';
        END;
        $$ LANGUAGE plpgsql IMMUTABLE
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_catalogue_item_facts_fingerprint(item_identity uuid)
        RETURNS bytea AS $$
            SELECT sha256(convert_to(
                '{"article_number":' || r7h1_json_string(i.article_number)
                || ',"brand_id":' || r7h1_json_string(i.brand_id::text)
                || ',"colour_name":' || r7h1_json_string(i.colour_name)
                || ',"display_name_en":' || r7h1_json_string(i.display_name_en)
                || ',"display_name_ru":' || r7h1_json_string(i.display_name_ru)
                || ',"issue_number":' || r7h1_json_string(i.issue_number)
                || ',"manufacturer_id":' || r7h1_json_string(i.manufacturer_id::text)
                || ',"name":' || r7h1_json_string(i.name)
                || ',"prototype_model":' || r7h1_json_string(i.prototype_model)
                || ',"release_date":' || r7h1_json_string(i.release_date::text)
                || ',"scale_id":' || r7h1_json_string(i.scale_id::text)
                || ',"series_id":' || r7h1_json_string(i.series_id::text) || '}',
                'UTF8'
            ))
              FROM catalogue_items i
             WHERE i.id = item_identity
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7h1_text_bytes(value text) RETURNS bytea AS $$
            SELECT int4send(octet_length(convert_to(value, 'UTF8')))
                || convert_to(value, 'UTF8')
        $$ LANGUAGE sql IMMUTABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_factual_dossier_fingerprint(packet_identity uuid) RETURNS bytea AS $$
            SELECT sha256(
                convert_to('r7-factual-dossier', 'UTF8') || decode('00', 'hex')
                || int4send(1)
                || uuid_send(p.id)
                || uuid_send(p.subject_identity_version_id)
                || decode(p.factual_dossier_json->>'catalogue_item_facts_fingerprint', 'hex')
                || decode(p.factual_dossier_json->>'subject_identity_fingerprint', 'hex')
                || decode(p.factual_dossier_json->>'packet_checksum', 'hex')
                || r7h1_text_bytes(p.factual_dossier_json->>'target_granularity')
                || r7h1_text_bytes(p.factual_dossier_json->>'target_view')
                || r7h1_text_bytes(p.factual_dossier_json #>> '{required_facts,canonical_name}')
                || r7h1_text_bytes(p.factual_dossier_json #>> '{required_facts,colour}')
                || r7h1_text_bytes(p.factual_dossier_json #>> '{required_facts,manufacturer}')
                || r7h1_text_bytes(p.factual_dossier_json #>> '{required_facts,model_number}')
                || r7h1_text_bytes(p.factual_dossier_json #>> '{required_facts,scale}')
            )
              FROM r7_generation_packets p
             WHERE p.id = packet_identity
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7h1_factual_dossier_is_valid(packet_identity uuid) RETURNS boolean AS $$
        DECLARE
            row_value record;
            dossier jsonb;
            facts jsonb;
            value text;
            key_name text;
        BEGIN
            SELECT p.*, s.identity_fingerprint, s.identity_json, s.facts_fingerprint,
                   job.expected_item_facts_fingerprint,
                   r7_catalogue_item_facts_fingerprint(job.catalogue_item_id)
                       AS current_item_facts_fingerprint
              INTO row_value
              FROM r7_generation_packets p
              JOIN r7_subject_identity_versions s ON s.id = p.subject_identity_version_id
              JOIN r7_media_recovery_jobs job ON job.id = p.job_id AND s.job_id = job.id
             WHERE p.id = packet_identity;
            IF NOT FOUND THEN RETURN false; END IF;
            dossier := row_value.factual_dossier_json;
            IF row_value.factual_dossier_schema_version IS DISTINCT FROM 1
               OR dossier IS NULL OR jsonb_typeof(dossier) <> 'object'
               OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(dossier) key)
                  IS DISTINCT FROM ARRAY[
                    'catalogue_item_facts_fingerprint', 'declaration', 'packet_checksum',
                    'packet_id', 'required_facts', 'schema_version',
                    'subject_identity_fingerprint', 'subject_identity_version_id',
                    'target_granularity', 'target_view'
                  ]
               OR dossier->>'schema_version' <> '1'
               OR dossier->>'packet_id' <> row_value.id::text
               OR dossier->>'subject_identity_version_id'
                    <> row_value.subject_identity_version_id::text
               OR dossier->>'catalogue_item_facts_fingerprint'
                    !~ '^[0-9a-f]{64}$'
               OR decode(dossier->>'catalogue_item_facts_fingerprint', 'hex')
                    IS DISTINCT FROM row_value.expected_item_facts_fingerprint
               OR row_value.facts_fingerprint
                    IS DISTINCT FROM row_value.expected_item_facts_fingerprint
               OR row_value.current_item_facts_fingerprint
                    IS DISTINCT FROM row_value.expected_item_facts_fingerprint
               OR EXISTS (
                    SELECT 1 FROM r7_subject_identity_versions newer
                     WHERE newer.supersedes_id = row_value.subject_identity_version_id
               )
               OR dossier->>'subject_identity_fingerprint' !~ '^[0-9a-f]{64}$'
               OR decode(dossier->>'subject_identity_fingerprint', 'hex')
                    IS DISTINCT FROM row_value.identity_fingerprint
               OR dossier->>'packet_checksum' !~ '^[0-9a-f]{64}$'
               OR decode(dossier->>'packet_checksum', 'hex')
                    IS DISTINCT FROM row_value.packet_checksum
               OR dossier->>'declaration' <> 'no_third_party_reference_pixels_supplied'
               OR dossier->>'target_granularity' NOT IN (
                    'exact_modification', 'base_vehicle', 'vehicle_family'
               )
               OR dossier->>'target_granularity'
                    IS DISTINCT FROM row_value.packet_json->>'prototype_granularity'
               OR dossier->>'target_view' NOT IN (
                    'front', 'front_three_quarter', 'rear', 'rear_three_quarter', 'side'
               )
               OR dossier->>'target_view'
                    IS DISTINCT FROM row_value.packet_json #>> '{rendering_instructions,view}'
            THEN RETURN false; END IF;
            facts := dossier->'required_facts';
            IF facts IS NULL OR jsonb_typeof(facts) <> 'object'
               OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(facts) key)
                  IS DISTINCT FROM ARRAY[
                    'canonical_name', 'colour', 'manufacturer', 'model_number', 'scale'
                  ]
            THEN RETURN false; END IF;
            FOREACH key_name IN ARRAY ARRAY[
                'canonical_name', 'colour', 'manufacturer', 'model_number', 'scale'
            ] LOOP
                value := facts->>key_name;
                IF jsonb_typeof(facts->key_name) <> 'string'
                   OR char_length(btrim(value)) NOT BETWEEN 1 AND 300
                   OR lower(btrim(value)) IN ('inferred', 'null', 'tbd', 'unknown')
                   OR value ~ '[[:cntrl:]]'
                   OR value IS DISTINCT FROM row_value.identity_json->>key_name
                THEN RETURN false; END IF;
            END LOOP;
            RETURN row_value.factual_dossier_fingerprint
                IS NOT DISTINCT FROM r7_factual_dossier_fingerprint(packet_identity);
        EXCEPTION WHEN others THEN
            RETURN false;
        END;
        $$ LANGUAGE plpgsql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_owner_reference_attestation_fingerprint(packet_identity uuid)
        RETURNS bytea AS $$
            SELECT sha256(
                convert_to('r7-owner-reference-attestation', 'UTF8') || decode('00', 'hex')
                || int4send(1)
                || uuid_send(p.id)
                || uuid_send(p.subject_identity_version_id)
                || uuid_send((p.owner_reference_attestation_json->>'owner_user_id')::uuid)
                || decode(
                    p.owner_reference_attestation_json->>'catalogue_item_facts_fingerprint', 'hex'
                )
                || decode(
                    p.owner_reference_attestation_json->>'factual_dossier_fingerprint', 'hex'
                )
                || int4send((p.owner_reference_attestation_json->>'reference_count')::integer)
                || r7h1_text_bytes(
                    p.owner_reference_attestation_json->>'scarce_evidence_basis'
                )
                || r7h1_text_bytes(
                    p.owner_reference_attestation_json->>'uncertainty_summary'
                )
                || r7h1_text_bytes('legal_clearance_not_claimed')
                || r7h1_text_bytes(
                    'oma_does_not_retain_redistribute_or_publish_reference_pixels'
                )
                || r7h1_text_bytes('output_must_be_new_rendering_not_source_reproduction')
                || r7h1_text_bytes('owner_accepts_external_reference_responsibility')
            )
              FROM r7_generation_packets p
             WHERE p.id = packet_identity
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7h1_owner_attestation_is_valid(packet_identity uuid) RETURNS boolean AS $$
        DECLARE
            row_value record;
            attestation jsonb;
        BEGIN
            SELECT p.*, job.authorized_owner_user_id, job.expected_item_facts_fingerprint
              INTO row_value
              FROM r7_generation_packets p
              JOIN r7_media_recovery_jobs job ON job.id = p.job_id
             WHERE p.id = packet_identity;
            IF NOT FOUND THEN RETURN false; END IF;
            attestation := row_value.owner_reference_attestation_json;
            IF row_value.owner_reference_attestation_version IS DISTINCT FROM 1
               OR attestation IS NULL OR jsonb_typeof(attestation) <> 'object'
               OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(attestation) key)
                  IS DISTINCT FROM ARRAY[
                    'catalogue_item_facts_fingerprint', 'declarations',
                    'factual_dossier_fingerprint', 'owner_user_id', 'packet_id',
                    'reference_count', 'scarce_evidence_basis', 'schema_version',
                    'subject_identity_version_id', 'uncertainty_summary'
                  ]
               OR attestation->>'schema_version' <> '1'
               OR attestation->>'packet_id' <> row_value.id::text
               OR attestation->>'subject_identity_version_id'
                    <> row_value.subject_identity_version_id::text
               OR attestation->>'owner_user_id' <> row_value.authorized_owner_user_id::text
               OR attestation->>'catalogue_item_facts_fingerprint' !~ '^[0-9a-f]{64}$'
               OR decode(attestation->>'catalogue_item_facts_fingerprint', 'hex')
                    IS DISTINCT FROM row_value.expected_item_facts_fingerprint
               OR attestation->>'factual_dossier_fingerprint' !~ '^[0-9a-f]{64}$'
               OR decode(attestation->>'factual_dossier_fingerprint', 'hex')
                    IS DISTINCT FROM row_value.factual_dossier_fingerprint
               OR attestation->>'reference_count' NOT IN ('1', '2')
               OR attestation->>'scarce_evidence_basis' NOT IN (
                    'prototype_photographs', 'scale_model_photograph', 'mixed'
               )
               OR char_length(btrim(attestation->>'uncertainty_summary')) NOT BETWEEN 1 AND 500
               OR attestation->>'uncertainty_summary' ~ '[[:cntrl:]]'
               OR jsonb_typeof(attestation->'declarations') <> 'array'
               OR (SELECT array_agg(value ORDER BY value)
                     FROM jsonb_array_elements_text(attestation->'declarations') value)
                  IS DISTINCT FROM ARRAY[
                    'legal_clearance_not_claimed',
                    'oma_does_not_retain_redistribute_or_publish_reference_pixels',
                    'output_must_be_new_rendering_not_source_reproduction',
                    'owner_accepts_external_reference_responsibility'
                  ]
            THEN RETURN false; END IF;
            RETURN row_value.owner_reference_attestation_fingerprint
                IS NOT DISTINCT FROM r7_owner_reference_attestation_fingerprint(packet_identity);
        EXCEPTION WHEN others THEN
            RETURN false;
        END;
        $$ LANGUAGE plpgsql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7_packet_evidence_fingerprint(packet_identity uuid) RETURNS bytea AS $$
            SELECT CASE p.evidence_mode
                WHEN 'licensed_visual_conditioning' THEN
                    r7_packet_reference_fingerprint(p.id)
                WHEN 'research_grounded_text_only' THEN sha256(
                    convert_to('r7-packet-evidence', 'UTF8') || decode('00', 'hex')
                    || convert_to('research_grounded_text_only', 'UTF8') || decode('00', 'hex')
                    || int4send(p.evidence_mode_version)
                    || p.factual_dossier_fingerprint
                )
                WHEN 'owner_guided_visual_reconstruction' THEN sha256(
                    convert_to('r7-packet-evidence', 'UTF8') || decode('00', 'hex')
                    || convert_to('owner_guided_visual_reconstruction', 'UTF8')
                    || decode('00', 'hex')
                    || int4send(p.evidence_mode_version)
                    || p.factual_dossier_fingerprint
                    || p.owner_reference_attestation_fingerprint
                    || convert_to('interactive_file_v1', 'UTF8')
                )
                ELSE NULL
            END
              FROM r7_generation_packets p
             WHERE p.id = packet_identity
        $$ LANGUAGE sql STABLE STRICT
        """
    )
    op.execute(
        """
        CREATE FUNCTION r7h1_packet_evidence_is_valid(packet_identity uuid) RETURNS boolean AS $$
            SELECT CASE p.evidence_mode
                WHEN 'licensed_visual_conditioning' THEN
                    p.evidence_mode_version = 1
                    AND p.platform_reference_pixels_supplied
                    AND NOT p.owner_external_reference_use_declared
                    AND (SELECT count(*) FROM r7_generation_packet_references membership
                          WHERE membership.packet_id = p.id) >= 1
                    AND (SELECT min(ordinal) FROM r7_generation_packet_references membership
                          WHERE membership.packet_id = p.id) = 1
                    AND (SELECT max(ordinal) FROM r7_generation_packet_references membership
                          WHERE membership.packet_id = p.id)
                        = (SELECT count(*) FROM r7_generation_packet_references membership
                            WHERE membership.packet_id = p.id)
                WHEN 'research_grounded_text_only' THEN
                    p.evidence_mode_version = 1
                    AND NOT p.platform_reference_pixels_supplied
                    AND NOT p.owner_external_reference_use_declared
                    AND NOT EXISTS (
                        SELECT 1 FROM r7_generation_packet_references membership
                         WHERE membership.packet_id = p.id
                    )
                    AND r7h1_factual_dossier_is_valid(p.id)
                WHEN 'owner_guided_visual_reconstruction' THEN
                    p.evidence_mode_version = 1
                    AND NOT p.platform_reference_pixels_supplied
                    AND p.owner_external_reference_use_declared
                    AND NOT EXISTS (
                        SELECT 1 FROM r7_generation_packet_references membership
                         WHERE membership.packet_id = p.id
                    )
                    AND r7h1_factual_dossier_is_valid(p.id)
                    AND r7h1_owner_attestation_is_valid(p.id)
                ELSE false
            END
              FROM r7_generation_packets p
             WHERE p.id = packet_identity
        $$ LANGUAGE sql STABLE STRICT
        """
    )


def _create_seal_trigger() -> None:
    op.execute(
        """
        CREATE FUNCTION r7_validate_packet_seal_update() RETURNS trigger AS $$
        DECLARE
            actor record;
            parent_job record;
            expected_fingerprint bytea;
        BEGIN
            IF OLD.assembly_state IS DISTINCT FROM 'assembling'
               OR NEW.assembly_state IS DISTINCT FROM 'sealed'
               OR OLD.reference_set_fingerprint IS NOT NULL
               OR NEW.reference_set_fingerprint IS NULL
               OR NEW.sealed_at IS NULL
               OR NEW.sealed_by_actor_id IS NULL
               OR NEW.seal_audit_correlation_id IS NULL
               OR (to_jsonb(NEW) - ARRAY[
                    'assembly_state', 'reference_set_fingerprint', 'sealed_at',
                    'sealed_by_actor_id', 'seal_audit_correlation_id'
                  ]) IS DISTINCT FROM
                  (to_jsonb(OLD) - ARRAY[
                    'assembly_state', 'reference_set_fingerprint', 'sealed_at',
                    'sealed_by_actor_id', 'seal_audit_correlation_id'
                  ]) THEN
                RAISE EXCEPTION 'R7 immutable packet permits only exact one-time sealing'
                    USING ERRCODE = '55000';
            END IF;
            IF NOT r7_actor_is_current(NEW.sealed_by_actor_id, 'packet_record') THEN
                RAISE EXCEPTION 'R7 packet seal current Owner authority is invalid'
                    USING ERRCODE = '42501';
            END IF;
            SELECT actor_kind, authority_kind, user_id INTO actor
              FROM r7_operation_actors WHERE id = NEW.sealed_by_actor_id;
            SELECT state, authorized_owner_user_id INTO parent_job
              FROM r7_media_recovery_jobs WHERE id = NEW.job_id FOR UPDATE;
            IF NOT FOUND
               OR parent_job.state NOT IN ('draft', 'ready', 'running')
               OR actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.user_id IS DISTINCT FROM parent_job.authorized_owner_user_id THEN
                RAISE EXCEPTION 'R7 packet seal requires the current authorized Owner'
                    USING ERRCODE = '42501';
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM r7_media_recovery_jobs job
                JOIN catalogue_items item ON item.id = job.catalogue_item_id
                WHERE job.id = NEW.job_id
                  AND item.merged_into_id IS NULL
                  AND job.expected_item_facts_fingerprint =
                      r7_catalogue_item_facts_fingerprint(item.id)
            ) THEN
                RAISE EXCEPTION 'R7 packet current item facts are invalid'
                    USING ERRCODE = '23514';
            END IF;
            IF NOT r7h1_packet_evidence_is_valid(NEW.id) THEN
                RAISE EXCEPTION 'R7 packet evidence shape is invalid'
                    USING ERRCODE = '23514';
            END IF;
            expected_fingerprint := r7_packet_evidence_fingerprint(NEW.id);
            IF NEW.reference_set_fingerprint IS DISTINCT FROM expected_fingerprint THEN
                RAISE EXCEPTION 'R7 packet evidence fingerprint is invalid'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_generation_packets_seal_only "
        "BEFORE UPDATE ON r7_generation_packets "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_packet_seal_update()"
    )


def _create_eligibility_function() -> None:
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
                  JOIN catalogue_items item ON item.id = job.catalogue_item_id
                 WHERE p.id = packet_identity
                   AND owner.status = 'active'
                   AND owner.deleted_at IS NULL
                   AND owner.is_owner_admin
                   AND item.merged_into_id IS NULL
                   AND job.expected_item_facts_fingerprint =
                       r7_catalogue_item_facts_fingerprint(item.id)
                   AND s.catalogue_item_id = item.id
                   AND s.facts_fingerprint = job.expected_item_facts_fingerprint
                   AND p.sanitized_for_provider
                   AND p.assembly_state = 'sealed'
                   AND p.reference_set_fingerprint = r7_packet_evidence_fingerprint(p.id)
                   AND r7h1_packet_evidence_is_valid(p.id)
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
                   AND (
                       p.evidence_mode <> 'licensed_visual_conditioning'
                       OR (
                           r7e_packet_is_eligible_v1(p.id)
                           AND NOT EXISTS (
                               SELECT 1
                                 FROM r7_generation_packet_references membership
                                 JOIN r7_source_reference_versions source
                                   ON source.id = membership.source_reference_version_id
                                WHERE membership.packet_id = p.id AND source.schema_version < 2
                           )
                       )
                   )
            )
        $$ LANGUAGE sql STABLE STRICT
        """
    )


def _replace_lineage_fingerprint(*, mode_aware: bool) -> None:
    before = (
        "r7_packet_reference_fingerprint(p.id)"
        if mode_aware
        else "r7_packet_evidence_fingerprint(p.id)"
    )
    after = (
        "r7_packet_evidence_fingerprint(p.id)"
        if mode_aware
        else "r7_packet_reference_fingerprint(p.id)"
    )
    op.execute(
        f"""
        DO $$
        DECLARE
            definition text;
            replaced text;
        BEGIN
            definition := pg_get_functiondef('r7_validate_lineage()'::regprocedure);
            replaced := replace(definition, '{before}', '{after}');
            IF replaced IS NOT DISTINCT FROM definition THEN
                RAISE EXCEPTION 'R7H.1 lineage fingerprint predicate not found'
                    USING ERRCODE = '55000';
            END IF;
            EXECUTE replaced;
        END;
        $$
        """
    )


def upgrade() -> None:
    op.add_column(
        "r7_generation_packets",
        sa.Column(
            "evidence_mode",
            sa.String(length=48),
            nullable=False,
            server_default="licensed_visual_conditioning",
        ),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column("evidence_mode_version", sa.SmallInteger(), nullable=False, server_default="1"),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column(
            "platform_reference_pixels_supplied",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column(
            "owner_external_reference_use_declared",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "r7_generation_packets", sa.Column("factual_dossier_schema_version", sa.SmallInteger())
    )
    op.add_column(
        "r7_generation_packets", sa.Column("factual_dossier_fingerprint", sa.LargeBinary(32))
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column("factual_dossier_json", postgresql.JSONB(astext_type=sa.Text())),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column("owner_reference_attestation_version", sa.SmallInteger()),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column("owner_reference_attestation_fingerprint", sa.LargeBinary(32)),
    )
    op.add_column(
        "r7_generation_packets",
        sa.Column("owner_reference_attestation_json", postgresql.JSONB(astext_type=sa.Text())),
    )
    op.create_check_constraint(
        "ck_r7_packet_evidence_mode",
        "r7_generation_packets",
        "evidence_mode IN ('licensed_visual_conditioning', "
        "'owner_guided_visual_reconstruction', 'research_grounded_text_only')",
    )
    op.create_check_constraint(
        "ck_r7_packet_evidence_mode_version",
        "r7_generation_packets",
        "evidence_mode_version = 1",
    )
    op.create_check_constraint(
        "ck_r7_packet_evidence_shape", "r7_generation_packets", _EVIDENCE_SHAPE
    )
    op.create_check_constraint(
        "ck_factual_dossier_fingerprint_sha256",
        "r7_generation_packets",
        "factual_dossier_fingerprint IS NULL OR octet_length(factual_dossier_fingerprint) = 32",
    )
    op.create_check_constraint(
        "ck_owner_reference_attestation_fingerprint_sha256",
        "r7_generation_packets",
        "owner_reference_attestation_fingerprint IS NULL "
        "OR octet_length(owner_reference_attestation_fingerprint) = 32",
    )
    _create_evidence_functions()
    op.execute("DROP TRIGGER trg_r7_generation_packets_seal_only ON r7_generation_packets")
    op.execute("DROP FUNCTION r7_validate_packet_seal_update()")
    _create_seal_trigger()
    op.execute("DROP FUNCTION r7e_packet_is_eligible(uuid)")
    _create_eligibility_function()
    _replace_lineage_fingerprint(mode_aware=True)
    for column in (
        "evidence_mode",
        "evidence_mode_version",
        "platform_reference_pixels_supplied",
        "owner_external_reference_use_declared",
    ):
        op.alter_column("r7_generation_packets", column, server_default=None)


def _create_legacy_seal_trigger() -> None:
    op.execute(
        """
        CREATE FUNCTION r7_validate_packet_seal_update() RETURNS trigger AS $$
        DECLARE
            actor record;
            parent_job record;
            expected_fingerprint bytea;
            membership_count integer;
            minimum_ordinal integer;
            maximum_ordinal integer;
        BEGIN
            IF OLD.assembly_state IS DISTINCT FROM 'assembling'
               OR NEW.assembly_state IS DISTINCT FROM 'sealed'
               OR OLD.reference_set_fingerprint IS NOT NULL
               OR NEW.reference_set_fingerprint IS NULL
               OR NEW.sealed_at IS NULL
               OR NEW.sealed_by_actor_id IS NULL
               OR NEW.seal_audit_correlation_id IS NULL
               OR (to_jsonb(NEW) - ARRAY[
                    'assembly_state', 'reference_set_fingerprint', 'sealed_at',
                    'sealed_by_actor_id', 'seal_audit_correlation_id'
                  ]) IS DISTINCT FROM
                  (to_jsonb(OLD) - ARRAY[
                    'assembly_state', 'reference_set_fingerprint', 'sealed_at',
                    'sealed_by_actor_id', 'seal_audit_correlation_id'
                  ]) THEN
                RAISE EXCEPTION 'R7 immutable packet permits only exact one-time sealing'
                    USING ERRCODE = '55000';
            END IF;
            IF NOT r7_actor_is_current(NEW.sealed_by_actor_id, 'packet_record') THEN
                RAISE EXCEPTION 'R7 packet seal current Owner authority is invalid'
                    USING ERRCODE = '42501';
            END IF;
            SELECT actor_kind, authority_kind, user_id INTO actor
              FROM r7_operation_actors WHERE id = NEW.sealed_by_actor_id;
            SELECT state, authorized_owner_user_id INTO parent_job
              FROM r7_media_recovery_jobs WHERE id = NEW.job_id FOR UPDATE;
            IF NOT FOUND
               OR parent_job.state NOT IN ('draft', 'ready', 'running')
               OR actor.actor_kind IS DISTINCT FROM 'user'
               OR actor.authority_kind IS DISTINCT FROM 'owner'
               OR actor.user_id IS DISTINCT FROM parent_job.authorized_owner_user_id THEN
                RAISE EXCEPTION 'R7 packet seal requires the current authorized Owner'
                    USING ERRCODE = '42501';
            END IF;
            SELECT count(*), min(ordinal), max(ordinal)
              INTO membership_count, minimum_ordinal, maximum_ordinal
              FROM r7_generation_packet_references WHERE packet_id = NEW.id;
            IF membership_count < 1 OR minimum_ordinal <> 1
               OR maximum_ordinal <> membership_count THEN
                RAISE EXCEPTION 'R7 packet sealing requires reference membership'
                    USING ERRCODE = '23514';
            END IF;
            expected_fingerprint := r7_packet_reference_fingerprint(NEW.id);
            IF NEW.reference_set_fingerprint IS DISTINCT FROM expected_fingerprint THEN
                RAISE EXCEPTION 'R7 packet reference-set fingerprint is invalid'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_r7_generation_packets_seal_only "
        "BEFORE UPDATE ON r7_generation_packets "
        "FOR EACH ROW EXECUTE FUNCTION r7_validate_packet_seal_update()"
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM r7_generation_packets
                 WHERE evidence_mode <> 'licensed_visual_conditioning'
            ) THEN
                RAISE EXCEPTION
                    'R7H.1 downgrade blocked: nonvisual packet evidence cannot be reinterpreted'
                    USING ERRCODE = '2BP01';
            END IF;
        END;
        $$
        """
    )
    _replace_lineage_fingerprint(mode_aware=False)
    op.execute("DROP FUNCTION r7e_packet_is_eligible(uuid)")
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
    op.execute("DROP TRIGGER trg_r7_generation_packets_seal_only ON r7_generation_packets")
    op.execute("DROP FUNCTION r7_validate_packet_seal_update()")
    _create_legacy_seal_trigger()
    op.execute("DROP FUNCTION r7h1_packet_evidence_is_valid(uuid)")
    op.execute("DROP FUNCTION r7_packet_evidence_fingerprint(uuid)")
    op.execute("DROP FUNCTION r7h1_owner_attestation_is_valid(uuid)")
    op.execute("DROP FUNCTION r7_owner_reference_attestation_fingerprint(uuid)")
    op.execute("DROP FUNCTION r7h1_factual_dossier_is_valid(uuid)")
    op.execute("DROP FUNCTION r7_factual_dossier_fingerprint(uuid)")
    op.execute("DROP FUNCTION r7h1_text_bytes(text)")
    op.execute("DROP FUNCTION IF EXISTS r7_catalogue_item_facts_fingerprint(uuid)")
    op.execute("DROP FUNCTION IF EXISTS r7h1_json_string(text)")
    for name in (
        "ck_owner_reference_attestation_fingerprint_sha256",
        "ck_factual_dossier_fingerprint_sha256",
        "ck_r7_packet_evidence_shape",
        "ck_r7_packet_evidence_mode_version",
        "ck_r7_packet_evidence_mode",
    ):
        op.drop_constraint(name, "r7_generation_packets", type_="check")
    for column in (
        "owner_reference_attestation_json",
        "owner_reference_attestation_fingerprint",
        "owner_reference_attestation_version",
        "factual_dossier_json",
        "factual_dossier_fingerprint",
        "factual_dossier_schema_version",
        "owner_external_reference_use_declared",
        "platform_reference_pixels_supplied",
        "evidence_mode_version",
        "evidence_mode",
    ):
        op.drop_column("r7_generation_packets", column)
