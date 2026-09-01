"""Add P3.2c Saratov variants and historical Catalogue evidence.

Revision ID: 20260901_0016
Revises: 20260831_0015
Create Date: 2026-09-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260901_0016"
down_revision: str | None = "20260831_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> tuple[sa.Column[object], sa.Column[object]]:
    return (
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
    )


def _period_columns() -> tuple[sa.Column[object], ...]:
    return (
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("period_precision", sa.String(length=20), nullable=True),
        sa.Column("period_display_text", sa.String(length=160), nullable=True),
    )


def _period_shape() -> str:
    return (
        "(period_start IS NULL AND period_end IS NULL AND period_precision IS NULL AND "
        "period_display_text IS NULL) OR (period_precision IS NOT NULL AND ("
        "(period_precision = 'unknown' AND period_start IS NULL AND period_end IS NULL) OR "
        "(period_precision = 'exact_day' AND period_start IS NOT NULL AND "
        "(period_end IS NULL OR period_end = period_start)) OR "
        "(period_precision = 'month' AND period_start IS NOT NULL AND "
        "EXTRACT(DAY FROM period_start) = 1 AND period_end IS NOT NULL AND "
        "period_end >= period_start AND period_end = (date_trunc('month', period_end) + "
        "INTERVAL '1 month' - INTERVAL '1 day')::date) OR "
        "(period_precision = 'year' AND period_start IS NOT NULL AND "
        "EXTRACT(MONTH FROM period_start) = 1 AND EXTRACT(DAY FROM period_start) = 1 AND "
        "period_end = (period_start + INTERVAL '1 year' - INTERVAL '1 day')::date) OR "
        "(period_precision = 'range' AND period_start IS NOT NULL AND period_end IS NOT NULL "
        "AND period_end >= period_start) OR "
        "(period_precision = 'approximate' AND period_start IS NOT NULL AND "
        "(period_end IS NULL OR period_end >= period_start) AND "
        "period_display_text IS NOT NULL AND btrim(period_display_text) <> '')))"
    )


def upgrade() -> None:
    op.create_table(
        "catalogue_variants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("designation", sa.String(length=240), nullable=True),
        sa.Column("normalized_designation", sa.String(length=500), nullable=True),
        sa.Column("execution_type", sa.String(length=24), nullable=False),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_fact_key", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "execution_type IN ('decoration', 'packaging', 'material', 'bundle', "
            "'transitional', 'other')",
            name="ck_catalogue_variants_execution_type",
        ),
        sa.CheckConstraint(
            "(designation IS NULL AND normalized_designation IS NULL) OR "
            "(designation IS NOT NULL AND char_length(btrim(designation)) > 0 AND "
            "normalized_designation IS NOT NULL AND "
            "char_length(btrim(normalized_designation)) > 0)",
            name="ck_catalogue_variants_designation_shape",
        ),
        sa.CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_variants_source_fact_key",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_variants_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["catalogue_source_records.id"],
            name="fk_catalogue_variants_source_record",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "catalogue_item_id", name="uq_catalogue_variants_id_item"),
        sa.UniqueConstraint(
            "source_record_id", "source_fact_key", name="uq_catalogue_variants_source_fact"
        ),
    )
    op.create_index("ix_catalogue_variants_item", "catalogue_variants", ["catalogue_item_id"])
    op.create_index(
        "ix_catalogue_variants_source_record", "catalogue_variants", ["source_record_id"]
    )
    op.create_index(
        "uq_catalogue_variants_item_designation_type",
        "catalogue_variants",
        ["catalogue_item_id", "normalized_designation", "execution_type"],
        unique=True,
        postgresql_where=sa.text("normalized_designation IS NOT NULL"),
    )

    op.create_table(
        "catalogue_article_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("namespace_key", sa.String(length=120), nullable=False),
        sa.Column("display_code", sa.String(length=100), nullable=False),
        sa.Column("normalized_code", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "namespace_key ~ '^[a-z0-9][a-z0-9._-]{0,119}$'",
            name="ck_catalogue_article_codes_namespace_key",
        ),
        sa.CheckConstraint(
            "char_length(btrim(display_code)) > 0",
            name="ck_catalogue_article_codes_display_code",
        ),
        sa.CheckConstraint(
            "char_length(btrim(normalized_code)) > 0",
            name="ck_catalogue_article_codes_normalized_code",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "namespace_key", "normalized_code", name="uq_catalogue_article_codes_namespace_code"
        ),
    )
    op.create_index(
        "ix_catalogue_article_codes_normalized", "catalogue_article_codes", ["normalized_code"]
    )

    op.create_table(
        "catalogue_article_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("article_code_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sequence_ordinal", sa.Integer(), nullable=True),
        *_period_columns(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_fact_key", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "sequence_ordinal IS NULL OR sequence_ordinal > 0",
            name="ck_catalogue_article_assignments_sequence",
        ),
        sa.CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_article_assignments_period_bounds",
        ),
        sa.CheckConstraint(_period_shape(), name="ck_catalogue_article_assignments_period_shape"),
        sa.CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_article_assignments_source_fact_key",
        ),
        sa.ForeignKeyConstraint(
            ["article_code_id"],
            ["catalogue_article_codes.id"],
            name="fk_catalogue_article_assignments_code",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_article_assignments_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_article_assignments_variant_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["catalogue_source_records.id"],
            name="fk_catalogue_article_assignments_source_record",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "catalogue_item_id", name="uq_catalogue_article_assignments_id_item"
        ),
        sa.UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_article_assignments_source_fact",
        ),
    )
    for name, columns in (
        ("ix_catalogue_article_assignments_item", ["catalogue_item_id"]),
        ("ix_catalogue_article_assignments_variant", ["catalogue_variant_id"]),
        ("ix_catalogue_article_assignments_code", ["article_code_id"]),
        ("ix_catalogue_article_assignments_source_record", ["source_record_id"]),
    ):
        op.create_index(name, "catalogue_article_assignments", columns)

    op.create_table(
        "catalogue_price_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("article_assignment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("raw_price_text", sa.String(length=100), nullable=False),
        *_period_columns(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_fact_key", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("amount > 0", name="ck_catalogue_price_evidence_amount"),
        sa.CheckConstraint(
            "currency_code ~ '^[A-Z]{3}$'", name="ck_catalogue_price_evidence_currency"
        ),
        sa.CheckConstraint(
            "char_length(btrim(raw_price_text)) > 0",
            name="ck_catalogue_price_evidence_raw_text",
        ),
        sa.CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_price_evidence_period_bounds",
        ),
        sa.CheckConstraint(_period_shape(), name="ck_catalogue_price_evidence_period_shape"),
        sa.CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_price_evidence_source_fact_key",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_price_evidence_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_price_evidence_variant_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["article_assignment_id", "catalogue_item_id"],
            ["catalogue_article_assignments.id", "catalogue_article_assignments.catalogue_item_id"],
            name="fk_catalogue_price_evidence_assignment_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["catalogue_source_records.id"],
            name="fk_catalogue_price_evidence_source_record",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_price_evidence_source_fact",
        ),
    )
    for name, columns in (
        ("ix_catalogue_price_evidence_item", ["catalogue_item_id"]),
        ("ix_catalogue_price_evidence_variant", ["catalogue_variant_id"]),
        ("ix_catalogue_price_evidence_assignment", ["article_assignment_id"]),
        ("ix_catalogue_price_evidence_source_record", ["source_record_id"]),
    ):
        op.create_index(name, "catalogue_price_evidence", columns)

    op.create_table(
        "catalogue_production_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("catalogue_variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("manufacturer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("sequence_ordinal", sa.Integer(), nullable=True),
        *_period_columns(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_fact_key", sa.String(length=500), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "role IN ('designed_by', 'tooling_owner', 'produced_by', 'assembled_by', 'other')",
            name="ck_catalogue_production_assignments_role",
        ),
        sa.CheckConstraint(
            "sequence_ordinal IS NULL OR sequence_ordinal > 0",
            name="ck_catalogue_production_assignments_sequence",
        ),
        sa.CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_production_assignments_period_bounds",
        ),
        sa.CheckConstraint(
            _period_shape(), name="ck_catalogue_production_assignments_period_shape"
        ),
        sa.CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_production_assignments_source_fact_key",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_catalogue_production_assignments_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_production_assignments_variant_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["manufacturer_id"],
            ["catalogue_manufacturers.id"],
            name="fk_catalogue_production_assignments_manufacturer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["catalogue_source_records.id"],
            name="fk_catalogue_production_assignments_source_record",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_production_assignments_source_fact",
        ),
    )
    for name, columns in (
        ("ix_catalogue_production_assignments_item", ["catalogue_item_id"]),
        ("ix_catalogue_production_assignments_variant", ["catalogue_variant_id"]),
        ("ix_catalogue_production_assignments_manufacturer", ["manufacturer_id"]),
        ("ix_catalogue_production_assignments_source_record", ["source_record_id"]),
    ):
        op.create_index(name, "catalogue_production_assignments", columns)


def downgrade() -> None:
    for table, indexes in (
        (
            "catalogue_production_assignments",
            (
                "ix_catalogue_production_assignments_source_record",
                "ix_catalogue_production_assignments_manufacturer",
                "ix_catalogue_production_assignments_variant",
                "ix_catalogue_production_assignments_item",
            ),
        ),
        (
            "catalogue_price_evidence",
            (
                "ix_catalogue_price_evidence_source_record",
                "ix_catalogue_price_evidence_assignment",
                "ix_catalogue_price_evidence_variant",
                "ix_catalogue_price_evidence_item",
            ),
        ),
        (
            "catalogue_article_assignments",
            (
                "ix_catalogue_article_assignments_source_record",
                "ix_catalogue_article_assignments_code",
                "ix_catalogue_article_assignments_variant",
                "ix_catalogue_article_assignments_item",
            ),
        ),
    ):
        for index in indexes:
            op.drop_index(index, table_name=table)
        op.drop_table(table)
    op.drop_index("ix_catalogue_article_codes_normalized", table_name="catalogue_article_codes")
    op.drop_table("catalogue_article_codes")
    op.drop_index("uq_catalogue_variants_item_designation_type", table_name="catalogue_variants")
    op.drop_index("ix_catalogue_variants_source_record", table_name="catalogue_variants")
    op.drop_index("ix_catalogue_variants_item", table_name="catalogue_variants")
    op.drop_table("catalogue_variants")
