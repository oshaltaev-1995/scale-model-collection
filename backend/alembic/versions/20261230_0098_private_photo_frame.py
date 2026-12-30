"""Store optional owner framing separately from originals and derivatives."""

import sqlalchemy as sa
from alembic import op

revision = "20261230_0098"
down_revision = "20261229_0097"
branch_labels = None
depends_on = None

_TABLES = ("media", "media_replacements")


def upgrade() -> None:
    for table in _TABLES:
        op.add_column(table, sa.Column("frame_x", sa.SmallInteger(), nullable=True))
        op.add_column(table, sa.Column("frame_y", sa.SmallInteger(), nullable=True))
        op.create_check_constraint(
            f"ck_{table}_frame",
            table,
            "(frame_x IS NULL AND frame_y IS NULL) OR "
            "(frame_x IS NOT NULL AND frame_y IS NOT NULL "
            "AND frame_x BETWEEN 0 AND 100 AND frame_y BETWEEN 0 AND 100)",
        )


def downgrade() -> None:
    for table in reversed(_TABLES):
        op.drop_constraint(f"ck_{table}_frame", table, type_="check")
        op.drop_column(table, "frame_y")
        op.drop_column(table, "frame_x")
