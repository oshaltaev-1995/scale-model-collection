"""Add durable private in-app notifications.

Revision ID: 20260926_0033
Revises: 20260925_0032
Create Date: 2026-09-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260926_0033"
down_revision: str | None = "20260925_0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recipient_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_type", sa.String(length=40), nullable=False),
        sa.Column("actor_public_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collection_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_comment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "notification_type IN ('item_comment_created', 'comment_reply_created')",
            name="ck_notifications_type",
        ),
        sa.ForeignKeyConstraint(
            ["actor_public_profile_id"],
            ["public_profiles.id"],
            name="fk_notifications_actor_profile",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["collection_item_id"],
            ["collection_items.id"],
            name="fk_notifications_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["users.id"],
            name="fk_notifications_recipient",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_comment_id", "collection_item_id"],
            ["public_item_comments.id", "public_item_comments.collection_item_id"],
            name="fk_notifications_source_comment_item",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_notifications_idempotency_key"),
    )
    op.create_index(
        "ix_notifications_recipient_created",
        "notifications",
        ["recipient_user_id", "created_at", "id"],
    )
    op.create_index(
        "ix_notifications_recipient_read",
        "notifications",
        ["recipient_user_id", "read_at"],
    )
    op.create_index("ix_notifications_actor", "notifications", ["actor_public_profile_id"])
    op.create_index("ix_notifications_item", "notifications", ["collection_item_id"])
    op.create_index("ix_notifications_source_comment", "notifications", ["source_comment_id"])


def downgrade() -> None:
    op.drop_table("notifications")
