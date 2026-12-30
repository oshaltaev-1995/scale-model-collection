"""Keep a bounded explanation with each independent outcome."""

import sqlalchemy as sa
from alembic import op

revision = "20261226_0093"
down_revision = "20261226_0092"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("moderation_appeals", sa.Column("explanation", sa.String(32)))
    op.create_check_constraint(
        "ck_appeal_explanation",
        "moderation_appeals",
        "explanation IS NULL OR (decision IS NOT NULL AND explanation IN "
        "('context_confirmed','context_changed','wrong_subject','missing_evidence'))",
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM moderation_appeals WHERE explanation IS NOT NULL)")
    ):
        raise RuntimeError("Preserve recorded explanations before downgrading.")
    op.drop_constraint("ck_appeal_explanation", "moderation_appeals", type_="check")
    op.drop_column("moderation_appeals", "explanation")
