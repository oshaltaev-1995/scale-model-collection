"""Participant receipts and one private attachment per direct message."""

import sqlalchemy as sa
from alembic import op

revision = "20261226_0094"
down_revision = "20261226_0093"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for slot in (1, 2):
        name = f"participant_{slot}_delivered_sequence"
        op.add_column(
            "direct_conversations",
            sa.Column(name, sa.BigInteger(), nullable=False, server_default=sa.text("0")),
        )
        op.create_check_constraint(
            f"ck_dm_delivered_{slot}", "direct_conversations", f"{name} BETWEEN 0 AND last_sequence"
        )
    for suffix, kind in [
        ("name", sa.String(160)),
        ("data", sa.LargeBinary()),
        ("preview", sa.LargeBinary()),
        ("size", sa.Integer()),
        ("photo", sa.Boolean()),
    ]:
        op.add_column("direct_messages", sa.Column(f"attachment_{suffix}", kind))
    op.create_check_constraint(
        "ck_dm_attachment",
        "direct_messages",
        "(attachment_name IS NULL AND attachment_data IS NULL AND attachment_preview IS NULL) OR (attachment_name IS NOT NULL AND attachment_data IS NOT NULL AND octet_length(attachment_data) BETWEEN 1 AND 8388608 AND moderation_removed_at IS NULL)",
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM direct_messages WHERE attachment_name IS NOT NULL)")
    ):
        raise RuntimeError("Archive message attachments before downgrading.")
    op.drop_constraint("ck_dm_attachment", "direct_messages", type_="check")
    for suffix in ("photo", "size", "preview", "data", "name"):
        op.drop_column("direct_messages", f"attachment_{suffix}")
    for slot in (1, 2):
        op.drop_constraint(f"ck_dm_delivered_{slot}", "direct_conversations", type_="check")
        op.drop_column("direct_conversations", f"participant_{slot}_delivered_sequence")
