"""Add opt-in notification email delivery state.

Revision ID: 20261003_0040
Revises: 20261002_0039
Create Date: 2026-10-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261003_0040"
down_revision: str | None = "20261002_0039"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification_email_preferences",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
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
            ["user_id"],
            ["users.id"],
            name="fk_notification_email_preferences_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "notification_email_deliveries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppression_reason", sa.String(length=40), nullable=True),
        sa.CheckConstraint(
            "NOT (sent_at IS NOT NULL AND suppressed_at IS NOT NULL)",
            name="ck_notification_email_deliveries_one_terminal_state",
        ),
        sa.CheckConstraint(
            "suppression_reason IS NULL OR suppression_reason IN "
            "('email_disabled', 'recipient_unavailable', 'email_unverified', "
            "'notification_unavailable')",
            name="ck_notification_email_deliveries_suppression_reason",
        ),
        sa.CheckConstraint(
            "(suppressed_at IS NULL AND suppression_reason IS NULL) OR "
            "(suppressed_at IS NOT NULL AND suppression_reason IS NOT NULL)",
            name="ck_notification_email_deliveries_suppression_shape",
        ),
        sa.ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.id"],
            name="fk_notification_email_deliveries_notification",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "notification_id",
            name="uq_notification_email_deliveries_notification",
        ),
    )
    op.create_index(
        "ix_notification_email_deliveries_notification",
        "notification_email_deliveries",
        ["notification_id"],
    )


def downgrade() -> None:
    op.drop_table("notification_email_deliveries")
    op.drop_table("notification_email_preferences")
