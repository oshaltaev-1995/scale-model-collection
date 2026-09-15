"""Add value-bound Catalogue fact provenance assertions.

Revision ID: 20260916_0023
Revises: 20260915_0022
Create Date: 2026-09-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260916_0023"
down_revision: str | None = "20260915_0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_fact_assertions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("catalogue_item_id", sa.UUID(), nullable=False),
        sa.Column("original_catalogue_item_id", sa.UUID(), nullable=False),
        sa.Column("fact_key", sa.String(length=40), nullable=False),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("value_sha256", sa.LargeBinary(length=32), nullable=False),
        sa.Column("evidence_origin", sa.String(length=48), nullable=False),
        sa.Column("evidence_status", sa.String(length=24), nullable=False),
        sa.Column("source_record_id", sa.UUID(), nullable=True),
        sa.Column("contribution_id", sa.UUID(), nullable=True),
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
            "fact_key IN ('manufacturer', 'brand', 'series', 'scale', 'name', "
            "'article_number', 'issue_number', 'prototype_model', 'colour_name', "
            "'release_date', 'alias')",
            name="ck_catalogue_fact_assertions_fact_key",
        ),
        sa.CheckConstraint(
            "evidence_origin IN ('external_dataset', 'manufacturer_documentation', "
            "'packaging', 'collector_reference', 'reviewed_user_contribution', "
            "'curated_historical_evidence', 'operator_curation', "
            "'derived_from_existing_source', 'other')",
            name="ck_catalogue_fact_assertions_origin",
        ),
        sa.CheckConstraint(
            "evidence_status IN ('verified', 'strong', 'supported', 'uncertain', 'conflicting')",
            name="ck_catalogue_fact_assertions_status",
        ),
        sa.CheckConstraint(
            "(source_record_id IS NOT NULL AND contribution_id IS NULL) OR "
            "(source_record_id IS NULL AND contribution_id IS NOT NULL)",
            name="ck_catalogue_fact_assertions_evidence_ref",
        ),
        sa.CheckConstraint(
            "octet_length(value_sha256) = 32",
            name="ck_catalogue_fact_assertions_value_sha256",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_fact_assertions_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["original_catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_fact_assertions_original_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["catalogue_source_records.id"],
            name="fk_catalogue_fact_assertions_source_record",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["contribution_id"],
            ["catalogue_contributions.id"],
            name="fk_catalogue_fact_assertions_contribution",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_catalogue_fact_assertions_item_fact",
        "catalogue_fact_assertions",
        ["catalogue_item_id", "fact_key"],
    )
    op.create_index(
        "ix_catalogue_fact_assertions_original_item",
        "catalogue_fact_assertions",
        ["original_catalogue_item_id"],
    )
    op.create_index(
        "ix_catalogue_fact_assertions_source_record",
        "catalogue_fact_assertions",
        ["source_record_id"],
    )
    op.create_index(
        "ix_catalogue_fact_assertions_contribution",
        "catalogue_fact_assertions",
        ["contribution_id"],
    )
    op.create_index(
        "uq_catalogue_fact_assertions_source_value",
        "catalogue_fact_assertions",
        ["source_record_id", "original_catalogue_item_id", "fact_key", "value_sha256"],
        unique=True,
        postgresql_where=sa.text("source_record_id IS NOT NULL"),
    )
    op.create_index(
        "uq_catalogue_fact_assertions_contribution_value",
        "catalogue_fact_assertions",
        ["contribution_id", "original_catalogue_item_id", "fact_key", "value_sha256"],
        unique=True,
        postgresql_where=sa.text("contribution_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("catalogue_fact_assertions")
