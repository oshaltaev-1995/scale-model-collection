"""Add explicit opt-in public profile identity.

Revision ID: 20260917_0024
Revises: 20260916_0023
Create Date: 2026-09-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260917_0024"
down_revision: str | None = "20260916_0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "public_profiles",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("handle", sa.String(length=32), nullable=False),
        sa.Column("normalized_handle", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=80), nullable=False),
        sa.Column("bio", sa.String(length=500), nullable=True),
        sa.Column("location", sa.String(length=100), nullable=True),
        sa.Column(
            "interests_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "links_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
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
            "handle = normalized_handle "
            "AND normalized_handle ~ '^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$' "
            "AND normalized_handle NOT LIKE '%--%'",
            name="ck_public_profiles_handle",
        ),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_public_profiles_status"),
        sa.CheckConstraint(
            "char_length(btrim(display_name)) BETWEEN 1 AND 80",
            name="ck_public_profiles_display_name",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name="fk_public_profiles_owner",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_user_id", name="uq_public_profiles_owner"),
        sa.UniqueConstraint("normalized_handle", name="uq_public_profiles_normalized_handle"),
    )
    op.create_index(
        "ix_public_profiles_status_handle",
        "public_profiles",
        ["status", "normalized_handle"],
    )


def downgrade() -> None:
    op.drop_table("public_profiles")
