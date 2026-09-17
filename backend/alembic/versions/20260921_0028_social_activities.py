"""Add privacy-safe social Activities.

Revision ID: 20260921_0028
Revises: 20260920_0027
Create Date: 2026-09-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260921_0028"
down_revision: str | None = "20260920_0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "social_activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_public_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("activity_type", sa.String(length=48), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("catalogue_contribution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("catalogue_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("subject_title", sa.String(length=240), nullable=False),
        sa.Column("subject_context", sa.String(length=24), nullable=True),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "activity_type IN ('collection_published', 'item_published', "
            "'catalogue_contribution_published')",
            name="ck_social_activities_type",
        ),
        sa.CheckConstraint(
            "(activity_type = 'collection_published' AND collection_id IS NOT NULL "
            "AND collection_item_id IS NULL AND catalogue_contribution_id IS NULL "
            "AND catalogue_item_id IS NULL AND subject_context IS NULL) OR "
            "(activity_type = 'item_published' AND collection_id IS NULL "
            "AND collection_item_id IS NOT NULL AND catalogue_contribution_id IS NULL "
            "AND catalogue_item_id IS NULL AND subject_context IS NULL) OR "
            "(activity_type = 'catalogue_contribution_published' "
            "AND collection_id IS NULL AND collection_item_id IS NULL "
            "AND catalogue_contribution_id IS NOT NULL AND catalogue_item_id IS NOT NULL "
            "AND subject_context IN ('missing_item', 'correction'))",
            name="ck_social_activities_subject_shape",
        ),
        sa.CheckConstraint(
            "char_length(btrim(subject_title)) BETWEEN 1 AND 240",
            name="ck_social_activities_subject_title",
        ),
        sa.CheckConstraint(
            "char_length(btrim(idempotency_key)) > 0",
            name="ck_social_activities_idempotency_key",
        ),
        sa.ForeignKeyConstraint(
            ["actor_public_profile_id"],
            ["public_profiles.id"],
            name="fk_social_activities_actor_profile",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id"],
            ["collections.id"],
            name="fk_social_activities_collection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_social_activities_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_contribution_id"],
            ["catalogue_contributions.id"],
            name="fk_social_activities_contribution",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalogue_item_id"],
            ["catalogue_items.id"],
            name="fk_social_activities_catalogue_item",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_social_activities_idempotency_key"),
    )
    op.create_index(
        "ix_social_activities_actor_created",
        "social_activities",
        ["actor_public_profile_id", "created_at", "id"],
    )
    op.create_index("ix_social_activities_collection", "social_activities", ["collection_id"])
    op.create_index("ix_social_activities_item", "social_activities", ["collection_item_id"])
    op.create_index(
        "ix_social_activities_contribution",
        "social_activities",
        ["catalogue_contribution_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_social_activities_contribution", table_name="social_activities")
    op.drop_index("ix_social_activities_item", table_name="social_activities")
    op.drop_index("ix_social_activities_collection", table_name="social_activities")
    op.drop_index("ix_social_activities_actor_created", table_name="social_activities")
    op.drop_table("social_activities")
