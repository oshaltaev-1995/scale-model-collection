"""Add fixed one-to-one direct messaging persistence.

Revision ID: 20261005_0042
Revises: 20261004_0041
Create Date: 2026-10-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261005_0042"
down_revision: str | None = "20261004_0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "direct_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("participant_1_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("participant_2_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("participant_1_erased_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("participant_2_erased_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sequence", sa.BigInteger(), nullable=False),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "participant_1_last_read_sequence",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "participant_2_last_read_sequence",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "participant_1_last_incoming_sequence",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "participant_2_last_incoming_sequence",
            sa.BigInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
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
            "((participant_1_user_id IS NOT NULL AND participant_1_erased_at IS NULL) OR "
            "(participant_1_user_id IS NULL AND participant_1_erased_at IS NOT NULL))",
            name="ck_direct_conversations_participant_1_shape",
        ),
        sa.CheckConstraint(
            "((participant_2_user_id IS NOT NULL AND participant_2_erased_at IS NULL) OR "
            "(participant_2_user_id IS NULL AND participant_2_erased_at IS NOT NULL))",
            name="ck_direct_conversations_participant_2_shape",
        ),
        sa.CheckConstraint(
            "participant_1_user_id IS NULL OR participant_2_user_id IS NULL OR "
            "participant_1_user_id < participant_2_user_id",
            name="ck_direct_conversations_canonical_pair",
        ),
        sa.CheckConstraint(
            "last_sequence > 0",
            name="ck_direct_conversations_last_sequence",
        ),
        sa.CheckConstraint(
            "participant_1_last_read_sequence >= 0 AND "
            "participant_1_last_read_sequence <= last_sequence",
            name="ck_direct_conversations_participant_1_read_sequence",
        ),
        sa.CheckConstraint(
            "participant_2_last_read_sequence >= 0 AND "
            "participant_2_last_read_sequence <= last_sequence",
            name="ck_direct_conversations_participant_2_read_sequence",
        ),
        sa.CheckConstraint(
            "participant_1_last_incoming_sequence >= 0 AND "
            "participant_1_last_incoming_sequence <= last_sequence",
            name="ck_direct_conversations_participant_1_incoming_sequence",
        ),
        sa.CheckConstraint(
            "participant_2_last_incoming_sequence >= 0 AND "
            "participant_2_last_incoming_sequence <= last_sequence",
            name="ck_direct_conversations_participant_2_incoming_sequence",
        ),
        sa.ForeignKeyConstraint(
            ["participant_1_user_id"],
            ["users.id"],
            name="fk_direct_conversations_participant_1_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["participant_2_user_id"],
            ["users.id"],
            name="fk_direct_conversations_participant_2_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_direct_conversations_live_pair",
        "direct_conversations",
        ["participant_1_user_id", "participant_2_user_id"],
        unique=True,
        postgresql_where=sa.text(
            "participant_1_user_id IS NOT NULL AND participant_2_user_id IS NOT NULL"
        ),
    )
    op.create_index(
        "ix_direct_conversations_participant_1_inbox",
        "direct_conversations",
        ["participant_1_user_id", sa.text("last_message_at DESC"), sa.text("id DESC")],
        postgresql_where=sa.text("participant_1_user_id IS NOT NULL"),
    )
    op.create_index(
        "ix_direct_conversations_participant_2_inbox",
        "direct_conversations",
        ["participant_2_user_id", sa.text("last_message_at DESC"), sa.text("id DESC")],
        postgresql_where=sa.text("participant_2_user_id IS NOT NULL"),
    )

    op.create_table(
        "direct_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False),
        sa.Column("sender_slot", sa.SmallInteger(), nullable=False),
        sa.Column("client_message_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("moderation_removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("sequence_no > 0", name="ck_direct_messages_sequence"),
        sa.CheckConstraint("sender_slot IN (1, 2)", name="ck_direct_messages_sender_slot"),
        sa.CheckConstraint(
            "((moderation_removed_at IS NULL AND body IS NOT NULL "
            "AND char_length(body) BETWEEN 1 AND 4000 AND body ~ '[^[:space:]]') OR "
            "(moderation_removed_at IS NOT NULL AND body IS NULL))",
            name="ck_direct_messages_body_shape",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["direct_conversations.id"],
            name="fk_direct_messages_conversation",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "conversation_id",
            "sequence_no",
            name="uq_direct_messages_conversation_sequence",
        ),
        sa.UniqueConstraint(
            "conversation_id",
            "sender_slot",
            "client_message_id",
            name="uq_direct_messages_sender_client_id",
        ),
    )


def downgrade() -> None:
    op.drop_table("direct_messages")
    op.drop_index(
        "ix_direct_conversations_participant_2_inbox",
        table_name="direct_conversations",
    )
    op.drop_index(
        "ix_direct_conversations_participant_1_inbox",
        table_name="direct_conversations",
    )
    op.drop_index("uq_direct_conversations_live_pair", table_name="direct_conversations")
    op.drop_table("direct_conversations")
