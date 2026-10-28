"""Add durable Owner Quick Publish intents and append-only step evidence.

Revision ID: 20261028_0063
Revises: 20261027_0062
Create Date: 2026-10-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261028_0063"
down_revision: str | None = "20261027_0062"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_media_quick_publish_intents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("authorization_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("rights_declaration_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("upload_identity_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("expected_item_lock_version", sa.Integer(), nullable=False),
        sa.Column("effective_item_lock_version", sa.Integer(), nullable=False),
        sa.Column("expected_item_facts_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("expected_selection_id", postgresql.UUID(as_uuid=True)),
        sa.Column("expected_selection_media_id", postgresql.UUID(as_uuid=True)),
        sa.Column("expected_selection_fingerprint", sa.LargeBinary(32)),
        sa.Column("expected_publication_id", postgresql.UUID(as_uuid=True)),
        sa.Column("expected_publication_event_number", sa.Integer()),
        sa.Column("initial_editorial_state", sa.String(16), nullable=False),
        sa.Column("authorize_suitability", sa.Boolean(), nullable=False),
        sa.Column("authorize_item_publication", sa.Boolean(), nullable=False),
        sa.Column("authorize_record_publication", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("current_step", sa.String(32), nullable=False),
        sa.Column("error_code", sa.String(100)),
        sa.Column("content_sha256", sa.LargeBinary(32)),
        sa.Column("media_review_fingerprint", sa.LargeBinary(32)),
        sa.Column("selection_id", postgresql.UUID(as_uuid=True)),
        sa.Column("selection_fingerprint", sa.LargeBinary(32)),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True)),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True)),
        sa.Column("public_derivative_id", postgresql.UUID(as_uuid=True)),
        sa.Column("finalized_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_upload', 'processing', 'advancing', 'stale', "
            "'blocked', 'failed', 'verification_failed', 'published')",
            name="ck_catalogue_media_quick_publish_status",
        ),
        sa.CheckConstraint(
            "current_step IN ('upload', 'processing', 'technical_approval', 'selection', "
            "'suitability', 'record_publication', 'image_publication', "
            "'public_verification', 'completed')",
            name="ck_catalogue_media_quick_publish_step",
        ),
        sa.CheckConstraint(
            "initial_editorial_state IN ('draft', 'published')",
            name="ck_catalogue_media_quick_publish_editorial",
        ),
        sa.CheckConstraint(
            "expected_item_lock_version >= 1 AND effective_item_lock_version >= 1",
            name="ck_catalogue_media_quick_publish_versions",
        ),
        sa.CheckConstraint(
            "octet_length(request_fingerprint) = 32 AND "
            "octet_length(authorization_fingerprint) = 32 AND "
            "octet_length(rights_declaration_fingerprint) = 32 AND "
            "octet_length(upload_identity_fingerprint) = 32 AND "
            "octet_length(expected_item_facts_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_required_fps",
        ),
        sa.CheckConstraint(
            "expected_selection_fingerprint IS NULL OR "
            "octet_length(expected_selection_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_expected_selection_fp",
        ),
        sa.CheckConstraint(
            "media_review_fingerprint IS NULL OR octet_length(media_review_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_review_fp",
        ),
        sa.CheckConstraint(
            "selection_fingerprint IS NULL OR octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_selection_fp",
        ),
        sa.CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_quick_publish_checksum",
        ),
        sa.CheckConstraint(
            "(expected_selection_media_id IS NULL AND "
            "expected_selection_fingerprint IS NULL AND expected_selection_id IS NULL) OR "
            "(expected_selection_media_id IS NOT NULL AND "
            "expected_selection_fingerprint IS NOT NULL)",
            name="ck_catalogue_media_quick_publish_expected_selection",
        ),
        sa.CheckConstraint(
            "(expected_publication_id IS NULL AND expected_publication_event_number IS NULL) OR "
            "(expected_publication_id IS NOT NULL AND expected_publication_event_number IS NOT NULL "
            "AND expected_publication_event_number > 0)",
            name="ck_catalogue_media_quick_publish_expected_publication",
        ),
        sa.CheckConstraint(
            "authorize_suitability AND authorize_item_publication",
            name="ck_catalogue_media_quick_publish_authority",
        ),
        sa.CheckConstraint(
            "initial_editorial_state <> 'draft' OR authorize_record_publication",
            name="ck_catalogue_media_quick_publish_draft_authority",
        ),
        sa.CheckConstraint(
            "status <> 'published' OR (publication_id IS NOT NULL AND "
            "public_derivative_id IS NOT NULL AND verified_at IS NOT NULL AND "
            "completed_at IS NOT NULL)",
            name="ck_catalogue_media_quick_publish_published_shape",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_media_quick_publish_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_quick_publish_media",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name="fk_catalogue_media_quick_publish_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expected_selection_id"],
            ["catalogue_item_media_selections.id"],
            name="fk_catalogue_media_quick_publish_expected_selection",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expected_selection_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_quick_publish_expected_media",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expected_publication_id"],
            ["catalogue_media_item_publications.id"],
            name="fk_catalogue_media_quick_publish_expected_publication",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["selection_id"],
            ["catalogue_item_media_selections.id"],
            name="fk_catalogue_media_quick_publish_selection",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["decision_id"],
            ["catalogue_item_media_decisions.id"],
            name="fk_catalogue_media_quick_publish_decision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["catalogue_media_item_publications.id"],
            name="fk_catalogue_media_quick_publish_publication",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["public_derivative_id"],
            ["catalogue_media_derivatives.id"],
            name="fk_catalogue_media_quick_publish_derivative",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("catalogue_media_id", name="uq_catalogue_media_quick_publish_media"),
        sa.UniqueConstraint("idempotency_key", name="uq_catalogue_media_quick_publish_key"),
    )
    op.create_index(
        "ix_catalogue_media_quick_publish_item_created",
        "catalogue_media_quick_publish_intents",
        ["catalogue_item_id", "created_at"],
    )
    op.create_index(
        "ix_catalogue_media_quick_publish_status_updated",
        "catalogue_media_quick_publish_intents",
        ["status", "updated_at"],
    )

    op.create_table(
        "catalogue_media_quick_publish_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("intent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_name", sa.String(32), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("outcome_code", sa.String(100), nullable=False),
        sa.Column("domain_resource_type", sa.String(80)),
        sa.Column("domain_resource_id", postgresql.UUID(as_uuid=True)),
        sa.Column(
            "evidence_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("attempt_number > 0", name="ck_quick_publish_step_attempt"),
        sa.CheckConstraint(
            "step_name IN ('processing', 'technical_approval', 'selection', 'suitability', "
            "'record_publication', 'image_publication', 'public_verification')",
            name="ck_quick_publish_step_name",
        ),
        sa.CheckConstraint(
            "status IN ('succeeded', 'skipped', 'retryable', 'failed')",
            name="ck_quick_publish_step_status",
        ),
        sa.CheckConstraint(
            "char_length(btrim(outcome_code)) > 0",
            name="ck_quick_publish_step_outcome",
        ),
        sa.ForeignKeyConstraint(
            ["intent_id"],
            ["catalogue_media_quick_publish_intents.id"],
            name="fk_quick_publish_steps_intent",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "intent_id",
            "step_name",
            "attempt_number",
            name="uq_catalogue_media_quick_publish_step_attempt",
        ),
    )
    op.create_index(
        "ix_quick_publish_steps_intent_created",
        "catalogue_media_quick_publish_steps",
        ["intent_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_quick_publish_steps_intent_created",
        table_name="catalogue_media_quick_publish_steps",
    )
    op.drop_table("catalogue_media_quick_publish_steps")
    op.drop_index(
        "ix_catalogue_media_quick_publish_status_updated",
        table_name="catalogue_media_quick_publish_intents",
    )
    op.drop_index(
        "ix_catalogue_media_quick_publish_item_created",
        table_name="catalogue_media_quick_publish_intents",
    )
    op.drop_table("catalogue_media_quick_publish_intents")
