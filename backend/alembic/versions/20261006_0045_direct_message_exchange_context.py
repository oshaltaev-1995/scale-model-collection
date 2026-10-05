"""Add immutable Exchange context to direct messages.

Revision ID: 20261006_0045
Revises: 20261005_0044
Create Date: 2026-10-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261006_0045"
down_revision: str | None = "20261005_0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("direct_messages", sa.Column("context_kind", sa.String(32), nullable=True))
    op.add_column(
        "direct_messages",
        sa.Column("exchange_offer_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_direct_messages_exchange_offer",
        "direct_messages",
        "collection_item_exchange_offers",
        ["exchange_offer_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_direct_messages_context_shape",
        "direct_messages",
        "((context_kind IS NULL AND exchange_offer_id IS NULL) OR context_kind = 'exchange_offer')",
    )
    op.create_check_constraint(
        "ck_direct_messages_removed_context",
        "direct_messages",
        "moderation_removed_at IS NULL OR (context_kind IS NULL AND exchange_offer_id IS NULL)",
    )
    op.create_index(
        "ix_direct_messages_exchange_offer",
        "direct_messages",
        ["exchange_offer_id"],
    )

    op.add_column(
        "direct_message_reports",
        sa.Column("evidence_context_kind", sa.String(32), nullable=True),
    )
    op.add_column(
        "direct_message_reports",
        sa.Column("evidence_context_state", sa.String(16), nullable=True),
    )
    op.create_check_constraint(
        "ck_direct_message_reports_context_shape",
        "direct_message_reports",
        "((evidence_context_kind IS NULL AND evidence_context_state IS NULL) OR "
        "(evidence_context_kind = 'exchange_offer' AND "
        "evidence_context_state IN ('available', 'unavailable')))",
    )
    op.create_check_constraint(
        "ck_direct_message_reports_purged_context",
        "direct_message_reports",
        "evidence_purged_at IS NULL OR "
        "(evidence_context_kind IS NULL AND evidence_context_state IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_direct_message_reports_purged_context",
        "direct_message_reports",
        type_="check",
    )
    op.drop_constraint(
        "ck_direct_message_reports_context_shape",
        "direct_message_reports",
        type_="check",
    )
    op.drop_column("direct_message_reports", "evidence_context_state")
    op.drop_column("direct_message_reports", "evidence_context_kind")

    op.drop_index("ix_direct_messages_exchange_offer", table_name="direct_messages")
    op.drop_constraint(
        "ck_direct_messages_removed_context",
        "direct_messages",
        type_="check",
    )
    op.drop_constraint(
        "ck_direct_messages_context_shape",
        "direct_messages",
        type_="check",
    )
    op.drop_constraint(
        "fk_direct_messages_exchange_offer",
        "direct_messages",
        type_="foreignkey",
    )
    op.drop_column("direct_messages", "exchange_offer_id")
    op.drop_column("direct_messages", "context_kind")
