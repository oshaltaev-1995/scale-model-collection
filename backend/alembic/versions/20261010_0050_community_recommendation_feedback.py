"""Add private Community recommendation feedback and rendered impressions.

Revision ID: 20261010_0050
Revises: 20261010_0049
Create Date: 2026-10-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261010_0050"
down_revision: str | None = "20261010_0049"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "post_impressions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("viewer_user_id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_id", sa.Uuid(), nullable=False),
        sa.Column("feed_source", sa.String(length=24), nullable=False),
        sa.Column("ranking_version", sa.String(length=32), nullable=False),
        sa.Column("delivered_position", sa.SmallInteger(), nullable=False),
        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("feed_source = 'for_you'", name="ck_post_impressions_feed_source"),
        sa.CheckConstraint(
            "char_length(ranking_version) BETWEEN 1 AND 32",
            name="ck_post_impressions_ranking_version",
        ),
        sa.CheckConstraint(
            "delivered_position BETWEEN 1 AND 256", name="ck_post_impressions_position"
        ),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_impressions_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["viewer_user_id"],
            ["users.id"],
            name="fk_post_impressions_viewer",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "viewer_user_id", "delivery_id", name="uq_post_impressions_viewer_delivery"
        ),
    )
    op.create_index(
        "ix_post_impressions_viewer_observed",
        "post_impressions",
        ["viewer_user_id", "observed_at", "post_id"],
    )
    op.create_index(
        "ix_post_impressions_post_observed", "post_impressions", ["post_id", "observed_at"]
    )

    op.create_table(
        "post_viewer_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("viewer_user_id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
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
            "kind IN ('hide', 'not_interested')", name="ck_post_viewer_preferences_kind"
        ),
        sa.ForeignKeyConstraint(
            ["post_id"],
            ["posts.id"],
            name="fk_post_viewer_preferences_post",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["viewer_user_id"],
            ["users.id"],
            name="fk_post_viewer_preferences_viewer",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "viewer_user_id", "post_id", name="uq_post_viewer_preferences_viewer_post"
        ),
    )
    op.create_index(
        "ix_post_viewer_preferences_viewer_kind_updated",
        "post_viewer_preferences",
        ["viewer_user_id", "kind", "updated_at", "post_id"],
    )

    op.create_table(
        "author_recommendation_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("viewer_user_id", sa.Uuid(), nullable=False),
        sa.Column("author_public_profile_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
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
        sa.CheckConstraint("kind = 'suppress'", name="ck_author_recommendation_preferences_kind"),
        sa.ForeignKeyConstraint(
            ["author_public_profile_id"],
            ["public_profiles.id"],
            name="fk_author_recommendation_preferences_author",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["viewer_user_id"],
            ["users.id"],
            name="fk_author_recommendation_preferences_viewer",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "viewer_user_id",
            "author_public_profile_id",
            name="uq_author_recommendation_preferences_viewer_author",
        ),
    )
    op.create_index(
        "ix_author_recommendation_preferences_viewer",
        "author_recommendation_preferences",
        ["viewer_user_id", "author_public_profile_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_author_recommendation_preferences_viewer",
        table_name="author_recommendation_preferences",
    )
    op.drop_table("author_recommendation_preferences")
    op.drop_index(
        "ix_post_viewer_preferences_viewer_kind_updated",
        table_name="post_viewer_preferences",
    )
    op.drop_table("post_viewer_preferences")
    op.drop_index("ix_post_impressions_post_observed", table_name="post_impressions")
    op.drop_index("ix_post_impressions_viewer_observed", table_name="post_impressions")
    op.drop_table("post_impressions")
