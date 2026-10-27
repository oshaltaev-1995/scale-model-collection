"""Add append-only per-item Catalogue media publication checkpoints.

Revision ID: 20261027_0062
Revises: 20261023_0061
Create Date: 2026-10-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261027_0062"
down_revision: str | None = "20261023_0061"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_media_item_publications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_number", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("policy_version", sa.String(80), nullable=False),
        sa.Column("catalogue_media_id", postgresql.UUID(as_uuid=True)),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True)),
        sa.Column("selection_id", postgresql.UUID(as_uuid=True)),
        sa.Column("content_sha256", sa.LargeBinary(32)),
        sa.Column("selection_fingerprint", sa.LargeBinary(32)),
        sa.Column("media_review_fingerprint", sa.LargeBinary(32)),
        sa.Column("canonical_review_fingerprint", sa.LargeBinary(32)),
        sa.Column("derivative_manifest_fingerprint", sa.LargeBinary(32)),
        sa.Column("item_facts_fingerprint", sa.LargeBinary(32)),
        sa.Column("readiness_fingerprint", sa.LargeBinary(32)),
        sa.Column("publication_request_fingerprint", sa.LargeBinary(32)),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("reason", sa.String(1000)),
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
            "event_number > 0", name="ck_catalogue_media_item_publications_event_number"
        ),
        sa.CheckConstraint(
            "event_type IN ('published', 'revoked')",
            name="ck_catalogue_media_item_publications_event_type",
        ),
        sa.CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_catalogue_media_item_publications_policy",
        ),
        sa.CheckConstraint(
            "(event_type = 'published' AND catalogue_media_id IS NOT NULL AND "
            "decision_id IS NOT NULL AND selection_id IS NOT NULL AND "
            "content_sha256 IS NOT NULL AND selection_fingerprint IS NOT NULL AND "
            "media_review_fingerprint IS NOT NULL AND "
            "canonical_review_fingerprint IS NOT NULL AND "
            "derivative_manifest_fingerprint IS NOT NULL AND "
            "item_facts_fingerprint IS NOT NULL AND readiness_fingerprint IS NOT NULL AND "
            "publication_request_fingerprint IS NOT NULL AND "
            "reason IS NULL) OR "
            "(event_type = 'revoked' AND catalogue_media_id IS NULL AND decision_id IS NULL AND "
            "selection_id IS NULL AND content_sha256 IS NULL AND "
            "selection_fingerprint IS NULL AND media_review_fingerprint IS NULL AND "
            "canonical_review_fingerprint IS NULL AND "
            "derivative_manifest_fingerprint IS NULL AND item_facts_fingerprint IS NULL AND "
            "readiness_fingerprint IS NULL AND publication_request_fingerprint IS NULL AND "
            "reason IS NOT NULL AND "
            "char_length(btrim(reason)) > 0)",
            name="ck_catalogue_media_item_publications_event_shape",
        ),
        sa.CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_item_publications_checksum",
        ),
        sa.CheckConstraint(
            "selection_fingerprint IS NULL OR octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_selection_fingerprint",
        ),
        sa.CheckConstraint(
            "media_review_fingerprint IS NULL OR octet_length(media_review_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_media_review_fingerprint",
        ),
        sa.CheckConstraint(
            "canonical_review_fingerprint IS NULL OR "
            "octet_length(canonical_review_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_canonical_review_fp",
        ),
        sa.CheckConstraint(
            "derivative_manifest_fingerprint IS NULL OR "
            "octet_length(derivative_manifest_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_derivative_fingerprint",
        ),
        sa.CheckConstraint(
            "item_facts_fingerprint IS NULL OR octet_length(item_facts_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_facts_fingerprint",
        ),
        sa.CheckConstraint(
            "readiness_fingerprint IS NULL OR octet_length(readiness_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_readiness_fingerprint",
        ),
        sa.CheckConstraint(
            "publication_request_fingerprint IS NULL OR "
            "octet_length(publication_request_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_request_fingerprint",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_media_item_publications_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id"],
            ["catalogue_media.id"],
            name="fk_catalogue_media_item_publications_media",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["decision_id"],
            ["catalogue_item_media_decisions.id"],
            name="fk_catalogue_media_item_publications_decision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["selection_id"],
            ["catalogue_item_media_selections.id"],
            name="fk_catalogue_media_item_publications_selection",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_catalogue_media_item_publications_actor",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "catalogue_item_id",
            "event_number",
            name="uq_catalogue_media_item_publications_item_event",
        ),
    )
    op.create_index(
        "ix_catalogue_media_item_publications_item_event",
        "catalogue_media_item_publications",
        ["catalogue_item_id", "event_number"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_catalogue_media_item_publications_item_event",
        table_name="catalogue_media_item_publications",
    )
    op.drop_table("catalogue_media_item_publications")
