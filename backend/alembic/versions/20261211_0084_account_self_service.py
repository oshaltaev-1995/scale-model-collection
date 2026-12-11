"""Private account settings and recoverable deletion requests.

Revision ID: 20261211_0084
Revises: 20261210_0083
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261211_0084"
down_revision: str | None = "20261210_0083"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("account_name", sa.String(100)))
    op.create_table(
        "account_email_changes",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column(
            "user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("original_email", sa.String(320), nullable=False),
        sa.Column("credential_digest", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("invalidated_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("expires_at > created_at", name="ck_account_email_change_expiry"),
    )
    op.create_index("ix_account_email_changes_user", "account_email_changes", ["user_id"])
    op.create_table(
        "account_deletion_requests",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column(
            "user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purge_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("recovery_invalidated_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "purge_after = requested_at + interval '30 days'", name="ck_account_deletion_grace"
        ),
    )
    op.create_index("ix_account_deletion_due", "account_deletion_requests", ["purge_after"])
    op.create_index(
        "uq_account_deletion_pending_user",
        "account_deletion_requests",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("cancelled_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("account_deletion_requests")
    op.drop_table("account_email_changes")
    op.drop_column("users", "account_name")
