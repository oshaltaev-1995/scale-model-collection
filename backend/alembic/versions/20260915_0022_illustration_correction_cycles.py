"""Allow bounded human-directed illustration correction cycles.

Revision ID: 20260915_0022
Revises: 20260913_0021
Create Date: 2026-09-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260915_0022"
down_revision: str | None = "20260913_0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_catalogue_illustration_attempts_bounded",
        "catalogue_illustration_attempts",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_illustration_attempts_bounded",
        "catalogue_illustration_attempts",
        "attempt_number BETWEEN 1 AND 99",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_catalogue_illustration_attempts_bounded",
        "catalogue_illustration_attempts",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_illustration_attempts_bounded",
        "catalogue_illustration_attempts",
        "attempt_number BETWEEN 1 AND 3",
    )
