"""One independent appeal per temporary posting restriction."""

import sqlalchemy as sa
from alembic import op

revision = "20261230_0099"
down_revision = "20261230_0098"
branch_labels = None
depends_on = None

_TABLE = "moderation_appeals"
_CHECK = "ck_appeal_channel"


def upgrade() -> None:
    op.drop_constraint(_CHECK, _TABLE, type_="check")
    op.create_check_constraint(
        _CHECK,
        _TABLE,
        "channel IN ('community','discussion','direct_message','restriction')",
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM moderation_appeals WHERE channel='restriction')")
    ):
        raise RuntimeError("Cannot downgrade while restriction appeals exist")
    op.drop_constraint(_CHECK, _TABLE, type_="check")
    op.create_check_constraint(
        _CHECK, _TABLE, "channel IN ('community','discussion','direct_message')"
    )
