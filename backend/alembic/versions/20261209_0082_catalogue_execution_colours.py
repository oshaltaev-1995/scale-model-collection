"""Explicit evidenced execution/colour combinations and exact media review history.

Revision ID: 20261209_0082
Revises: 20261209_0081
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261209_0082"
down_revision: str | None = "20261209_0081"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EXECUTION_TEXT = {
    "display_name_ru": 240,
    "display_name_en": 240,
    "livery_ru": 500,
    "livery_en": 500,
    "modification_ru": 500,
    "modification_en": 500,
    "equipment_ru": 1000,
    "equipment_en": 1000,
}
_STATE = "confirmation_state IN ('draft', 'confirmed', 'hold', 'excluded')"


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    ]


def upgrade() -> None:
    op.add_column(
        "catalogue_variants",
        sa.Column("confirmation_state", sa.String(16), nullable=False, server_default="draft"),
    )
    op.add_column(
        "catalogue_variants",
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
    )
    for name, length in _EXECUTION_TEXT.items():
        op.add_column("catalogue_variants", sa.Column(name, sa.String(length)))
    op.create_check_constraint(
        "ck_catalogue_variants_confirmation_state", "catalogue_variants", _STATE
    )
    op.create_check_constraint(
        "ck_catalogue_variants_display_order", "catalogue_variants", "display_order >= 0"
    )
    op.create_table(
        "catalogue_colour_variants",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("catalogue_item_id", sa.UUID(), nullable=False),
        sa.Column("execution_id", sa.UUID(), nullable=False),
        sa.Column("colour_key", sa.String(120), nullable=False),
        sa.Column("name_ru", sa.String(240), nullable=False),
        sa.Column("name_en", sa.String(240)),
        sa.Column("colour_hex", sa.String(7)),
        sa.Column("confirmation_state", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "source_record_id",
            sa.UUID(),
            sa.ForeignKey("catalogue_source_records.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source_fact_key", sa.String(500), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("id", "catalogue_item_id", name="uq_catalogue_colour_variants_id_item"),
        sa.UniqueConstraint("execution_id", "colour_key", name="uq_catalogue_colour_variants_key"),
        sa.UniqueConstraint(
            "source_record_id", "source_fact_key", name="uq_catalogue_colour_variants_source_fact"
        ),
        sa.ForeignKeyConstraint(
            ["execution_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_colour_variants_execution_item",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_STATE, name="ck_catalogue_colour_variants_confirmation_state"),
        sa.CheckConstraint("display_order >= 0", name="ck_catalogue_colour_variants_display_order"),
        sa.CheckConstraint(
            "char_length(btrim(colour_key)) > 0", name="ck_catalogue_colour_variants_key"
        ),
        sa.CheckConstraint(
            "char_length(btrim(name_ru)) > 0", name="ck_catalogue_colour_variants_name"
        ),
        sa.CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_colour_variants_source_fact",
        ),
        sa.CheckConstraint(
            "colour_hex IS NULL OR colour_hex ~ '^#[0-9A-Fa-f]{6}$'",
            name="ck_catalogue_colour_variants_hex",
        ),
    )
    op.create_index(
        "ix_catalogue_colour_variants_execution",
        "catalogue_colour_variants",
        ["execution_id", "display_order", "id"],
    )
    op.create_index(
        "ix_catalogue_colour_variants_item", "catalogue_colour_variants", ["catalogue_item_id"]
    )
    op.create_unique_constraint(
        "uq_catalogue_media_id_item", "catalogue_media", ["id", "catalogue_item_id"]
    )
    op.create_table(
        "catalogue_colour_media_reviews",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("catalogue_item_id", sa.UUID(), nullable=False),
        sa.Column("colour_variant_id", sa.UUID(), nullable=False),
        sa.Column("catalogue_media_id", sa.UUID(), nullable=False),
        sa.Column(
            "reviewer_user_id",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("review_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("snapshot_json", postgresql.JSONB(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["colour_variant_id", "catalogue_item_id"],
            ["catalogue_colour_variants.id", "catalogue_colour_variants.catalogue_item_id"],
            name="fk_catalogue_colour_media_reviews_colour_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_media_id", "catalogue_item_id"],
            ["catalogue_media.id", "catalogue_media.catalogue_item_id"],
            name="fk_catalogue_colour_media_reviews_media_item",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('approved', 'withdrawn')",
            name="ck_catalogue_colour_media_reviews_decision",
        ),
        sa.CheckConstraint(
            "octet_length(review_fingerprint) = 32",
            name="ck_catalogue_colour_media_reviews_fingerprint",
        ),
    )
    op.create_index(
        "ix_catalogue_colour_media_reviews_latest",
        "catalogue_colour_media_reviews",
        ["colour_variant_id", "created_at", "id"],
    )


def downgrade() -> None:
    # Evidence and exact approval history require an explicit recovery plan;
    # downgrade must never discard them or arbitrarily choose a base cover.
    populated = op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM catalogue_colour_variants) OR "
            "EXISTS (SELECT 1 FROM catalogue_colour_media_reviews) OR "
            "EXISTS (SELECT 1 FROM catalogue_variants WHERE confirmation_state <> 'draft' "
            "OR display_order <> 0 OR display_name_ru IS NOT NULL OR display_name_en IS NOT NULL "
            "OR livery_ru IS NOT NULL OR livery_en IS NOT NULL OR modification_ru IS NOT NULL "
            "OR modification_en IS NOT NULL OR equipment_ru IS NOT NULL OR equipment_en IS NOT NULL)"
        )
    )
    if populated:
        raise RuntimeError(
            "Cannot downgrade execution/colour foundation while presentation evidence or media review history exists; preserve/export it under an explicit recovery plan."
        )
    op.drop_table("catalogue_colour_media_reviews")
    op.drop_constraint("uq_catalogue_media_id_item", "catalogue_media", type_="unique")
    op.drop_table("catalogue_colour_variants")
    op.drop_constraint("ck_catalogue_variants_display_order", "catalogue_variants", type_="check")
    op.drop_constraint(
        "ck_catalogue_variants_confirmation_state", "catalogue_variants", type_="check"
    )
    for name in [*_EXECUTION_TEXT, "display_order", "confirmation_state"]:
        op.drop_column("catalogue_variants", name)
