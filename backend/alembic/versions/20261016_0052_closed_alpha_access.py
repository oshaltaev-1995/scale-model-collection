"""Add Closed Alpha participation, Owner/Admin and invitation state.

Revision ID: 20261016_0052
Revises: 20261010_0051
Create Date: 2026-10-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261016_0052"
down_revision: str | None = "20261010_0051"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_owner_admin", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "users",
        sa.Column(
            "closed_alpha_participant", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )
    op.create_table(
        "closed_alpha_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email_digest", sa.String(length=64), nullable=False),
        sa.Column("accepted_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["accepted_user_id"],
            ["users.id"],
            name="fk_closed_alpha_invitations_user",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "length(email_digest) = 64",
            name="ck_closed_alpha_invitations_email_digest_length",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email_digest", name="uq_closed_alpha_invitations_email_digest"),
    )


def downgrade() -> None:
    op.drop_table("closed_alpha_invitations")
    op.drop_column("users", "closed_alpha_participant")
    op.drop_column("users", "is_owner_admin")
