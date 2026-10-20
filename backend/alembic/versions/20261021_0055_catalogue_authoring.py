"""Add Catalogue authoring and immutable publication memberships.

Revision ID: 20261021_0055
Revises: 20261020_0054
"""

import hashlib
import json
from collections.abc import Sequence
from uuid import UUID, uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from scale_model_collection.catalogue_presentation_groups import SARATOV_HISTORICAL_LINEAGE

revision: str = "20261021_0055"
down_revision: str | None = "20261020_0054"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SARATOV_GROUP_ID = UUID("53ab2cd4-13b0-4d97-b94c-32e0ab184f4c")


def _selection_fingerprint(
    item_id: UUID, media_id: UUID, attempt_id: UUID | None, checksum: bytes
) -> bytes:
    payload = {
        "attempt_id": str(attempt_id) if attempt_id else None,
        "content_sha256": checksum.hex(),
        "item_id": str(item_id),
        "media_id": str(media_id),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


def _membership_fingerprint(item_ids: list[UUID]) -> bytes:
    return hashlib.sha256("\n".join(str(value) for value in item_ids).encode()).digest()


def _editorial_columns(table: str, *, item: bool = False) -> None:
    op.add_column(table, sa.Column("display_name_en", sa.String(240 if item else 200)))
    op.add_column(table, sa.Column("description_en", sa.Text()))
    op.add_column(table, sa.Column("description_ru", sa.Text()))
    op.add_column(
        table,
        sa.Column("editorial_state", sa.String(16), nullable=False, server_default="published"),
    )
    op.add_column(table, sa.Column("published_at", sa.DateTime(timezone=True)))
    op.add_column(table, sa.Column("archived_at", sa.DateTime(timezone=True)))
    op.add_column(
        table, sa.Column("lock_version", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column(
        table, sa.Column("display_order", sa.Integer(), nullable=False, server_default="0")
    )
    op.create_check_constraint(
        f"ck_{table}_editorial_state",
        table,
        "editorial_state IN ('draft', 'published', 'archived')",
    )
    op.create_check_constraint(f"ck_{table}_lock_version", table, "lock_version >= 1")
    op.create_check_constraint(f"ck_{table}_display_order", table, "display_order >= 0")


def upgrade() -> None:
    op.add_column("users", sa.Column("onboarding_version", sa.SmallInteger()))
    op.add_column("users", sa.Column("onboarding_outcome", sa.String(16)))
    op.add_column("users", sa.Column("onboarding_completed_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "ck_users_onboarding_shape",
        "users",
        "(onboarding_version IS NULL AND onboarding_outcome IS NULL AND onboarding_completed_at IS NULL) OR (onboarding_version = 1 AND onboarding_outcome IN ('completed', 'skipped') AND onboarding_completed_at IS NOT NULL)",
    )

    _editorial_columns("catalogue_manufacturers")
    op.add_column("catalogue_manufacturers", sa.Column("display_name_ru", sa.String(200)))
    op.add_column("catalogue_manufacturers", sa.Column("official_website_url", sa.String(2048)))
    _editorial_columns("catalogue_series")
    op.add_column("catalogue_series", sa.Column("display_name_ru", sa.String(200)))
    op.add_column(
        "catalogue_series",
        sa.Column("release_state", sa.String(16), nullable=False, server_default="unknown"),
    )
    op.add_column(
        "catalogue_series",
        sa.Column(
            "catalogue_completeness", sa.String(16), nullable=False, server_default="unknown"
        ),
    )
    op.add_column("catalogue_series", sa.Column("expected_item_count", sa.Integer()))
    op.add_column("catalogue_series", sa.Column("composition_source_url", sa.String(2048)))
    op.add_column("catalogue_series", sa.Column("composition_source_note", sa.Text()))
    op.add_column("catalogue_series", sa.Column("release_start", sa.Date()))
    op.add_column("catalogue_series", sa.Column("release_end", sa.Date()))
    op.add_column(
        "catalogue_series",
        sa.Column(
            "release_date_precision", sa.String(16), nullable=False, server_default="unknown"
        ),
    )
    op.create_check_constraint(
        "ck_catalogue_series_release_state",
        "catalogue_series",
        "release_state IN ('ongoing', 'completed', 'unknown')",
    )
    op.create_check_constraint(
        "ck_catalogue_series_completeness",
        "catalogue_series",
        "catalogue_completeness IN ('complete', 'incomplete', 'unknown')",
    )
    op.create_check_constraint(
        "ck_catalogue_series_release_date_precision",
        "catalogue_series",
        "release_date_precision IN ('exact_day', 'year', 'unknown')",
    )
    op.create_check_constraint(
        "ck_catalogue_series_expected_item_count",
        "catalogue_series",
        "expected_item_count IS NULL OR expected_item_count >= 0",
    )
    op.create_check_constraint(
        "ck_catalogue_series_release_dates",
        "catalogue_series",
        "release_end IS NULL OR release_start IS NULL OR release_end >= release_start",
    )
    _editorial_columns("catalogue_items", item=True)
    op.execute(
        "UPDATE catalogue_items SET editorial_state='archived', archived_at=merged_at WHERE merged_into_id IS NOT NULL"
    )

    op.create_table(
        "catalogue_presentation_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.String(200), nullable=False),
        sa.Column("display_name_en", sa.String(200), nullable=False),
        sa.Column("display_name_ru", sa.String(200), nullable=False),
        sa.Column("description_en", sa.Text()),
        sa.Column("description_ru", sa.Text()),
        sa.Column("editorial_state", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("lock_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "char_length(btrim(key)) > 0", name="ck_catalogue_presentation_groups_key"
        ),
        sa.CheckConstraint(
            "editorial_state IN ('draft','published','archived')",
            name="ck_catalogue_presentation_groups_editorial_state",
        ),
        sa.CheckConstraint("lock_version >= 1", name="ck_catalogue_presentation_groups_lock"),
        sa.CheckConstraint(
            "display_order >= 0", name="ck_catalogue_presentation_groups_display_order"
        ),
        sa.UniqueConstraint("key", name="uq_catalogue_presentation_groups_key"),
    )
    op.create_table(
        "catalogue_presentation_group_items",
        sa.Column(
            "presentation_group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_presentation_groups.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "catalogue_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "presentation_group_id", "ordinal", name="uq_catalogue_presentation_group_items_order"
        ),
        sa.CheckConstraint("ordinal > 0", name="ck_catalogue_presentation_group_items_ordinal"),
    )
    op.create_index(
        "ix_catalogue_presentation_group_items_item",
        "catalogue_presentation_group_items",
        ["catalogue_item_id"],
    )

    op.create_table(
        "catalogue_content_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("scope_kind", sa.String(32), nullable=False),
        sa.Column("scope_key", sa.String(200), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("membership_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "published_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("superseded_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint(
            "scope_kind",
            "scope_key",
            "revision_number",
            name="uq_catalogue_content_revision_number",
        ),
        sa.CheckConstraint(
            "scope_kind IN ('manufacturer','series','presentation_group')",
            name="ck_catalogue_content_revisions_scope_kind",
        ),
        sa.CheckConstraint(
            "status IN ('preparing','published','superseded')",
            name="ck_catalogue_content_revisions_status",
        ),
        sa.CheckConstraint("revision_number > 0", name="ck_catalogue_content_revisions_number"),
        sa.CheckConstraint("item_count >= 0", name="ck_catalogue_content_revisions_item_count"),
        sa.CheckConstraint(
            "octet_length(membership_fingerprint)=32",
            name="ck_catalogue_content_revisions_fingerprint",
        ),
    )
    op.create_index(
        "uq_catalogue_content_revisions_active_scope",
        "catalogue_content_revisions",
        ["scope_kind", "scope_key"],
        unique=True,
        postgresql_where=sa.text("status='published'"),
    )
    op.create_table(
        "catalogue_content_revision_items",
        sa.Column(
            "revision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_content_revisions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "catalogue_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "revision_id", "ordinal", name="uq_catalogue_content_revision_items_order"
        ),
        sa.CheckConstraint("ordinal>0", name="ck_catalogue_content_revision_items_ordinal"),
    )
    op.create_index(
        "ix_catalogue_content_revision_items_item",
        "catalogue_content_revision_items",
        ["catalogue_item_id"],
    )

    op.create_table(
        "catalogue_item_media_selections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "catalogue_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "catalogue_media_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_media.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "illustration_attempt_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_illustration_attempts.id", ondelete="RESTRICT"),
        ),
        sa.Column("content_sha256", sa.LargeBinary(32), nullable=False),
        sa.Column("selection_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("source", sa.String(24), nullable=False),
        sa.Column(
            "selected_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("superseded_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "source IN ('factory','manual_upload','migration')",
            name="ck_catalogue_item_media_selections_source",
        ),
        sa.CheckConstraint(
            "octet_length(content_sha256)=32", name="ck_catalogue_item_media_selections_checksum"
        ),
        sa.CheckConstraint(
            "octet_length(selection_fingerprint)=32",
            name="ck_catalogue_item_media_selections_fingerprint",
        ),
    )
    op.create_index(
        "uq_catalogue_item_media_selections_active_item",
        "catalogue_item_media_selections",
        ["catalogue_item_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.create_index(
        "ix_catalogue_item_media_selections_media",
        "catalogue_item_media_selections",
        ["catalogue_media_id", "created_at"],
    )

    op.create_table(
        "catalogue_media_cohort_publication_items",
        sa.Column(
            "publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_media_cohort_publications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "catalogue_item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "catalogue_media_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_media.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "decision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_item_media_decisions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "selection_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("catalogue_item_media_selections.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.LargeBinary(32), nullable=False),
        sa.Column("selection_fingerprint", sa.LargeBinary(32), nullable=False),
        sa.UniqueConstraint(
            "publication_id", "ordinal", name="uq_catalogue_media_publication_items_order"
        ),
        sa.CheckConstraint("ordinal>0", name="ck_catalogue_media_publication_items_ordinal"),
        sa.CheckConstraint(
            "octet_length(content_sha256)=32", name="ck_catalogue_media_publication_items_checksum"
        ),
        sa.CheckConstraint(
            "octet_length(selection_fingerprint)=32",
            name="ck_catalogue_media_publication_items_fingerprint",
        ),
    )
    op.create_index(
        "ix_catalogue_media_publication_items_item",
        "catalogue_media_cohort_publication_items",
        ["catalogue_item_id"],
    )

    _backfill(op.get_bind())


def _backfill(bind: sa.Connection) -> None:
    present_ids = set(
        bind.execute(
            sa.text("SELECT id FROM catalogue_items WHERE id=ANY(:ids)"),
            {"ids": list(SARATOV_HISTORICAL_LINEAGE.item_ids)},
        ).scalars()
    )
    if present_ids and present_ids != set(SARATOV_HISTORICAL_LINEAGE.item_ids):
        raise RuntimeError("partial Saratov lineage cannot be migrated safely")
    if present_ids:
        bind.execute(
            sa.text(
                "INSERT INTO catalogue_presentation_groups "
                "(id,key,display_name_en,display_name_ru,editorial_state,display_order) "
                "VALUES (:id,:key,'Saratov historical lineage',"
                "'Саратовская историческая линия','published',20)"
            ),
            {"id": SARATOV_GROUP_ID, "key": SARATOV_HISTORICAL_LINEAGE.key},
        )
        for ordinal, item_id in enumerate(SARATOV_HISTORICAL_LINEAGE.item_ids, 1):
            bind.execute(
                sa.text(
                    "INSERT INTO catalogue_presentation_group_items VALUES (:group_id,:item_id,:ordinal)"
                ),
                {"group_id": SARATOV_GROUP_ID, "item_id": item_id, "ordinal": ordinal},
            )
        revision_id = uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO catalogue_content_revisions "
                "(id,scope_kind,scope_key,revision_number,status,item_count,"
                "membership_fingerprint,published_at) VALUES "
                "(:id,'presentation_group',:key,1,'published',52,:fingerprint,"
                "CURRENT_TIMESTAMP)"
            ),
            {
                "id": revision_id,
                "key": SARATOV_HISTORICAL_LINEAGE.key,
                "fingerprint": _membership_fingerprint(list(SARATOV_HISTORICAL_LINEAGE.item_ids)),
            },
        )
        for ordinal, item_id in enumerate(SARATOV_HISTORICAL_LINEAGE.item_ids, 1):
            bind.execute(
                sa.text(
                    "INSERT INTO catalogue_content_revision_items VALUES (:revision_id,:item_id,:ordinal)"
                ),
                {"revision_id": revision_id, "item_id": item_id, "ordinal": ordinal},
            )

    scopes: list[tuple[str, UUID]] = [
        ("series", scope_id)
        for scope_id in bind.execute(
            sa.text(
                "SELECT DISTINCT series_id FROM catalogue_items "
                "WHERE series_id IS NOT NULL AND editorial_state='published' "
                "AND merged_into_id IS NULL ORDER BY series_id"
            )
        ).scalars()
    ]
    scopes.extend(
        ("manufacturer", scope_id)
        for scope_id in bind.execute(
            sa.text(
                "SELECT DISTINCT manufacturer_id FROM catalogue_items "
                "WHERE series_id IS NULL AND editorial_state='published' "
                "AND merged_into_id IS NULL ORDER BY manufacturer_id"
            )
        ).scalars()
    )
    for scope_kind, scope_id in scopes:
        scope_query = (
            "SELECT id FROM catalogue_items WHERE series_id=:scope_id "
            "AND editorial_state='published' AND merged_into_id IS NULL "
            "ORDER BY display_order,id"
            if scope_kind == "series"
            else "SELECT id FROM catalogue_items WHERE manufacturer_id=:scope_id "
            "AND series_id IS NULL AND editorial_state='published' "
            "AND merged_into_id IS NULL ORDER BY display_order,id"
        )
        item_ids = list(bind.execute(sa.text(scope_query), {"scope_id": scope_id}).scalars())
        revision_id = uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO catalogue_content_revisions "
                "(id,scope_kind,scope_key,revision_number,status,item_count,"
                "membership_fingerprint,published_at) "
                "VALUES (:id,:kind,:key,1,'published',:count,:fingerprint,CURRENT_TIMESTAMP)"
            ),
            {
                "id": revision_id,
                "kind": scope_kind,
                "key": str(scope_id),
                "count": len(item_ids),
                "fingerprint": _membership_fingerprint(item_ids),
            },
        )
        for ordinal, item_id in enumerate(item_ids, 1):
            bind.execute(
                sa.text(
                    "INSERT INTO catalogue_content_revision_items VALUES "
                    "(:revision_id,:item_id,:ordinal)"
                ),
                {"revision_id": revision_id, "item_id": item_id, "ordinal": ordinal},
            )

    rows = (
        bind.execute(
            sa.text("""SELECT DISTINCT ON (p.catalogue_item_id) p.catalogue_item_id, m.id media_id, a.id attempt_id, m.content_sha256
        FROM catalogue_illustration_item_plans p JOIN catalogue_illustration_jobs j ON j.id=p.illustration_job_id
        JOIN catalogue_illustration_attempts a ON a.illustration_job_id=j.id AND a.attempt_number=j.selected_attempt_number
        JOIN catalogue_media m ON m.id=a.catalogue_media_id WHERE j.status='published' AND m.content_sha256 IS NOT NULL ORDER BY p.catalogue_item_id, a.created_at DESC""")
        )
        .mappings()
        .all()
    )
    selected = {row["catalogue_item_id"] for row in rows}
    rows += (
        bind.execute(
            sa.text("""SELECT DISTINCT ON (m.catalogue_item_id) m.catalogue_item_id, m.id media_id, NULL::uuid attempt_id, m.content_sha256
        FROM catalogue_media m WHERE m.processing_status='approved' AND m.is_primary AND m.content_sha256 IS NOT NULL AND NOT (m.catalogue_item_id=ANY(:selected))
        ORDER BY m.catalogue_item_id, m.created_at DESC"""),
            {"selected": list(selected)},
        )
        .mappings()
        .all()
    )
    for row in rows:
        selection_id = uuid4()
        fingerprint = _selection_fingerprint(
            row["catalogue_item_id"], row["media_id"], row["attempt_id"], row["content_sha256"]
        )
        bind.execute(
            sa.text(
                "INSERT INTO catalogue_item_media_selections (id,catalogue_item_id,catalogue_media_id,illustration_attempt_id,content_sha256,selection_fingerprint,source) VALUES (:id,:item_id,:media_id,:attempt_id,:checksum,:fingerprint,:source)"
            ),
            {
                "id": selection_id,
                "item_id": row["catalogue_item_id"],
                "media_id": row["media_id"],
                "attempt_id": row["attempt_id"],
                "checksum": row["content_sha256"],
                "fingerprint": fingerprint,
                "source": "factory" if row["attempt_id"] else "migration",
            },
        )

    publications = (
        bind.execute(
            sa.text(
                "SELECT id,scope_kind,scope_key,item_count FROM catalogue_media_cohort_publications WHERE revoked_at IS NULL"
            )
        )
        .mappings()
        .all()
    )
    for publication in publications:
        if (
            publication["scope_kind"] == "presentation_group"
            and publication["scope_key"] == SARATOV_HISTORICAL_LINEAGE.key
        ):
            ids = list(SARATOV_HISTORICAL_LINEAGE.item_ids)
        elif publication["scope_kind"] == "series":
            ids = list(
                bind.execute(
                    sa.text(
                        "SELECT id FROM catalogue_items WHERE series_id=CAST(:key AS uuid) AND merged_into_id IS NULL ORDER BY id"
                    ),
                    {"key": publication["scope_key"]},
                ).scalars()
            )
        else:
            raise RuntimeError("unknown active Catalogue media publication scope")
        if len(ids) != publication["item_count"]:
            raise RuntimeError("active Catalogue media publication membership mismatch")
        for ordinal, item_id in enumerate(ids, 1):
            row = (
                bind.execute(
                    sa.text("""SELECT s.id selection_id,s.catalogue_media_id,s.content_sha256,s.selection_fingerprint,d.id decision_id
                FROM catalogue_item_media_selections s JOIN catalogue_item_media_decisions d ON d.catalogue_item_id=s.catalogue_item_id AND d.superseded_at IS NULL
                WHERE s.catalogue_item_id=:item_id AND s.superseded_at IS NULL AND d.decision='suitable' AND d.selection_fingerprint=s.selection_fingerprint"""),
                    {"item_id": item_id},
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise RuntimeError(
                    "active Catalogue media publication lacks exact selection evidence"
                )
            bind.execute(
                sa.text(
                    "INSERT INTO catalogue_media_cohort_publication_items VALUES (:publication_id,:item_id,:media_id,:decision_id,:selection_id,:ordinal,:checksum,:fingerprint)"
                ),
                {
                    "publication_id": publication["id"],
                    "item_id": item_id,
                    "media_id": row["catalogue_media_id"],
                    "decision_id": row["decision_id"],
                    "selection_id": row["selection_id"],
                    "ordinal": ordinal,
                    "checksum": row["content_sha256"],
                    "fingerprint": row["selection_fingerprint"],
                },
            )


def downgrade() -> None:
    op.drop_table("catalogue_media_cohort_publication_items")
    op.drop_table("catalogue_item_media_selections")
    op.drop_table("catalogue_content_revision_items")
    op.drop_table("catalogue_content_revisions")
    op.drop_table("catalogue_presentation_group_items")
    op.drop_table("catalogue_presentation_groups")
    for column in (
        "release_date_precision",
        "release_end",
        "release_start",
        "composition_source_note",
        "composition_source_url",
        "expected_item_count",
        "catalogue_completeness",
        "release_state",
        "display_name_ru",
    ):
        op.drop_column("catalogue_series", column)
    for column in ("official_website_url", "display_name_ru"):
        op.drop_column("catalogue_manufacturers", column)
    for table in ("catalogue_items", "catalogue_series", "catalogue_manufacturers"):
        for column in (
            "display_order",
            "lock_version",
            "archived_at",
            "published_at",
            "editorial_state",
            "description_ru",
            "description_en",
            "display_name_en",
        ):
            op.drop_column(table, column)
    op.drop_constraint("ck_users_onboarding_shape", "users", type_="check")
    op.drop_column("users", "onboarding_completed_at")
    op.drop_column("users", "onboarding_outcome")
    op.drop_column("users", "onboarding_version")
