"""Keep established conversations open, mark only new first-contact requests."""

import sqlalchemy as sa
from alembic import op

revision = "20261226_0091"
down_revision = "20261224_0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "direct_conversations",
        sa.Column("contact_request", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_check_constraint(
        "ck_direct_conversations_contact_request",
        "direct_conversations",
        "NOT contact_request OR last_sequence = 1",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_direct_conversations_contact_request", "direct_conversations", type_="check"
    )
    op.drop_column("direct_conversations", "contact_request")
