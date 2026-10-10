"""Add normalized Community interest graph derived state.

Revision ID: 20261010_0049
Revises: 20261010_0048
Create Date: 2026-10-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261010_0049"
down_revision: str | None = "20261010_0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "interest_terms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("namespace", sa.String(length=48), nullable=False),
        sa.Column("kind", sa.String(length=48), nullable=False),
        sa.Column("stable_key", sa.String(length=200), nullable=False),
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
            "namespace ~ '^[a-z][a-z0-9-]{0,47}$'", name="ck_interest_terms_namespace"
        ),
        sa.CheckConstraint("kind ~ '^[a-z][a-z0-9-]{0,47}$'", name="ck_interest_terms_kind"),
        sa.CheckConstraint(
            "char_length(btrim(stable_key)) BETWEEN 1 AND 200",
            name="ck_interest_terms_stable_key",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("namespace", "kind", "stable_key", name="uq_interest_terms_identity"),
    )
    op.create_index(
        "ix_interest_terms_namespace_kind", "interest_terms", ["namespace", "kind", "id"]
    )

    op.create_table(
        "post_interest_terms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("term_id", sa.Uuid(), nullable=False),
        sa.Column("extractor_version", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("extractor_version > 0", name="ck_post_interest_terms_version"),
        sa.ForeignKeyConstraint(
            ["post_id"], ["posts.id"], name="fk_post_interest_terms_post", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["interest_terms.id"],
            name="fk_post_interest_terms_term",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "term_id", name="uq_post_interest_terms_post_term"),
    )
    op.create_index(
        "ix_post_interest_terms_term_post", "post_interest_terms", ["term_id", "post_id"]
    )
    op.create_index("ix_post_interest_terms_post", "post_interest_terms", ["post_id", "term_id"])

    op.create_table(
        "user_interest_signals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("term_id", sa.Uuid(), nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("strength", sa.Numeric(precision=8, scale=3), nullable=False),
        sa.Column("profile_version", sa.SmallInteger(), nullable=False),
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
            "source_kind IN ('collection', 'saved_post', 'reaction', 'comment', 'authored_post')",
            name="ck_user_interest_signals_source_kind",
        ),
        sa.CheckConstraint("evidence_count > 0", name="ck_user_interest_signals_evidence_count"),
        sa.CheckConstraint("strength > 0", name="ck_user_interest_signals_strength"),
        sa.CheckConstraint("profile_version > 0", name="ck_user_interest_signals_version"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_interest_signals_user", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["interest_terms.id"],
            name="fk_user_interest_signals_term",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "term_id", "source_kind", name="uq_user_interest_signals_source"
        ),
    )
    op.create_index(
        "ix_user_interest_signals_user_term", "user_interest_signals", ["user_id", "term_id"]
    )
    op.create_index(
        "ix_user_interest_signals_term_user", "user_interest_signals", ["term_id", "user_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_user_interest_signals_term_user", table_name="user_interest_signals")
    op.drop_index("ix_user_interest_signals_user_term", table_name="user_interest_signals")
    op.drop_table("user_interest_signals")
    op.drop_index("ix_post_interest_terms_post", table_name="post_interest_terms")
    op.drop_index("ix_post_interest_terms_term_post", table_name="post_interest_terms")
    op.drop_table("post_interest_terms")
    op.drop_index("ix_interest_terms_namespace_kind", table_name="interest_terms")
    op.drop_table("interest_terms")
