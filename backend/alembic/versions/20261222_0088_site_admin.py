"""Allow the owner to delegate site management without granting ownership."""

import sqlalchemy as sa
from alembic import op

revision: str = "20261222_0088"
down_revision: str | None = "20261221_0087"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_site_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "is_site_admin")
