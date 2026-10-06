"""Close account-erasure and private-export schema gaps.

Revision ID: 20261006_0046
Revises: 20261006_0045
Create Date: 2026-10-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261006_0046"
down_revision: str | None = "20261006_0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _foreign_key(
    name: str,
    table: str,
    column: str,
    *,
    ondelete: str,
) -> None:
    op.create_foreign_key(name, table, "users", [column], ["id"], ondelete=ondelete)


def upgrade() -> None:
    op.drop_constraint("ck_export_jobs_output_kind", "export_jobs", type_="check")
    op.create_check_constraint(
        "ck_export_jobs_output_kind",
        "export_jobs",
        "output_kind IN ('portable_backup', 'readable_xlsx', 'account_data')",
    )

    op.drop_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'approved' AND reviewed_at IS NOT NULL "
        "AND resulting_catalogue_item_id IS NOT NULL) OR "
        "(status = 'rejected' AND reviewed_at IS NOT NULL "
        "AND review_note IS NOT NULL AND char_length(btrim(review_note)) > 0 "
        "AND resulting_catalogue_item_id IS NULL)",
    )

    changes = (
        (
            "catalogue_contributions",
            "contributor_user_id",
            "fk_catalogue_contributions_contributor",
            True,
        ),
        (
            "catalogue_contributions",
            "reviewer_user_id",
            "fk_catalogue_contributions_reviewer",
            False,
        ),
        ("catalogue_merges", "reviewer_user_id", "fk_catalogue_merges_reviewer", True),
        ("catalogue_media", "submitter_user_id", "fk_catalogue_media_submitter", True),
        ("catalogue_media", "reviewer_user_id", "fk_catalogue_media_reviewer", False),
        (
            "catalogue_illustration_jobs",
            "reviewer_user_id",
            "fk_catalogue_illustration_jobs_reviewer",
            False,
        ),
    )
    for table, column, constraint, required in changes:
        op.drop_constraint(constraint, table, type_="foreignkey")
        if required:
            op.alter_column(table, column, existing_type=sa.Uuid(), nullable=True)
        _foreign_key(constraint, table, column, ondelete="SET NULL")

    collection_dependents = (
        (
            "collection_items",
            "collection_items_collection_id_owner_user_id_fkey",
            "collection_id",
        ),
        ("import_jobs", "fk_import_jobs_collection_owner", "target_collection_id"),
        ("export_jobs", "fk_export_jobs_collection_owner", "collection_id"),
    )
    for table, constraint, collection_column in collection_dependents:
        op.drop_constraint(constraint, table, type_="foreignkey")
        op.create_foreign_key(
            constraint,
            table,
            "collections",
            [collection_column, "owner_user_id"],
            ["id", "owner_user_id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    collection_dependents = (
        (
            "export_jobs",
            "fk_export_jobs_collection_owner",
            "collection_id",
        ),
        ("import_jobs", "fk_import_jobs_collection_owner", "target_collection_id"),
        (
            "collection_items",
            "collection_items_collection_id_owner_user_id_fkey",
            "collection_id",
        ),
    )
    for table, constraint, collection_column in collection_dependents:
        op.drop_constraint(constraint, table, type_="foreignkey")
        op.create_foreign_key(
            constraint,
            table,
            "collections",
            [collection_column, "owner_user_id"],
            ["id", "owner_user_id"],
            ondelete="RESTRICT",
        )

    changes = (
        (
            "catalogue_illustration_jobs",
            "reviewer_user_id",
            "fk_catalogue_illustration_jobs_reviewer",
            False,
        ),
        ("catalogue_media", "reviewer_user_id", "fk_catalogue_media_reviewer", False),
        ("catalogue_media", "submitter_user_id", "fk_catalogue_media_submitter", True),
        ("catalogue_merges", "reviewer_user_id", "fk_catalogue_merges_reviewer", True),
        (
            "catalogue_contributions",
            "reviewer_user_id",
            "fk_catalogue_contributions_reviewer",
            False,
        ),
        (
            "catalogue_contributions",
            "contributor_user_id",
            "fk_catalogue_contributions_contributor",
            True,
        ),
    )
    for table, column, constraint, required in changes:
        op.drop_constraint(constraint, table, type_="foreignkey")
        if required:
            op.alter_column(table, column, existing_type=sa.Uuid(), nullable=False)
        _foreign_key(constraint, table, column, ondelete="RESTRICT")

    op.drop_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_catalogue_contributions_review_shape",
        "catalogue_contributions",
        "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
        "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL) OR "
        "(status = 'approved' AND reviewer_user_id IS NOT NULL AND reviewed_at IS NOT NULL "
        "AND resulting_catalogue_item_id IS NOT NULL) OR "
        "(status = 'rejected' AND reviewer_user_id IS NOT NULL AND reviewed_at IS NOT NULL "
        "AND review_note IS NOT NULL AND char_length(btrim(review_note)) > 0 "
        "AND resulting_catalogue_item_id IS NULL)",
    )

    op.drop_constraint("ck_export_jobs_output_kind", "export_jobs", type_="check")
    op.create_check_constraint(
        "ck_export_jobs_output_kind",
        "export_jobs",
        "output_kind IN ('portable_backup', 'readable_xlsx')",
    )
