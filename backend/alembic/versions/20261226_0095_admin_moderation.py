"""Retire standalone moderation grants without promoting any accounts.

Both the upgrade and rollback preserve existing owner and site admin flags.
On rollback any former standalone grants must be reviewed and reissued explicitly.
"""

import sqlalchemy as sa
from alembic import op

revision = "20261226_0095"
down_revision = "20261226_0094"
branch_labels = None
depends_on = None

_REVOKE = "UPDATE users SET is_community_moderator = false WHERE is_community_moderator"


def upgrade() -> None:
    # Keep the column for the previous release, but never turn its grants into admin rights.
    op.execute(_REVOKE)


def downgrade() -> None:
    # Early development databases already applied a draft that removed the column.
    op.add_column(
        "users",
        sa.Column(
            "is_community_moderator",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        if_not_exists=True,
    )
    op.execute(_REVOKE)
