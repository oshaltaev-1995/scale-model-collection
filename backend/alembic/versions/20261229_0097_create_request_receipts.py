"""Remember successful create commands independently of their mutable resources."""

import sqlalchemy as sa
from alembic import op

revision = "20261229_0097"
down_revision = "20261229_0096"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "create_request_receipts",
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("operation", sa.String(32), nullable=False),
        sa.Column("client_request_id", sa.Uuid(), nullable=False),
        sa.Column("request_fingerprint", sa.LargeBinary(), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("actor_user_id", "operation", "client_request_id"),
        sa.CheckConstraint(
            "operation IN ('collection_item', 'presentation_group', 'collection_media')",
            name="ck_create_request_receipts_operation",
        ),
        sa.CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_create_request_receipts_fingerprint",
        ),
    )


def downgrade() -> None:
    # Preserve the created resources. Only the ability to recognise retries is lost.
    op.drop_table("create_request_receipts")
