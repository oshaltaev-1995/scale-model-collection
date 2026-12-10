"""Persist ordered factory navigation without changing catalogue identities.

Revision ID: 20261210_0083
Revises: 20261209_0082
"""

from collections.abc import Sequence
from uuid import NAMESPACE_URL, UUID, uuid5

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_0083"
down_revision: str | None = "20261209_0082"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GROUP_KEY = "soviet-factory-models"
GROUP_ID = uuid5(NAMESPACE_URL, "https://omaverstas.com/catalogue/groups/" + GROUP_KEY)
MEMBERS = (
    "4f9986d6-379d-44f9-bdf1-d9ef28e7b8c3",  # Dvigatel
    "341af179-ae8e-42fe-8385-0d87dab124c6",  # Elektropribor
    "714fc65d-3b48-49fd-8eb8-e01c71bcbf27",  # Progress
    "77b11b5e-db2b-4a6f-9a8e-73cd880700ee",  # GAZ
    "0cbd4e34-f2d7-4578-928d-7b622bc43f23",  # Vega
    "f4e9b9f8-5516-44b1-a555-d6871144e88b",  # RAAZ
    "d5feefa5-97be-4b19-b330-735c578d6aef",  # KEMZ
    "94dbeed7-1eb1-4b4e-9f52-69535dace5a8",  # UAZ
    "6bebc258-124e-4b5a-af88-3a6351ea5a06",  # Kyiv
    "96c44123-4381-4e57-90c7-d30952afbde0",  # Elektromash (Kherson)
    "03b4e264-e382-4da3-88c6-d8c62f3ba9e9",  # Existing unified remakes catalogue
)
KYIV_ID = UUID(MEMBERS[8])
REMAKES_ID = UUID("03b4e264-e382-4da3-88c6-d8c62f3ba9e9")
REMAKES_SERIES_ID = UUID("e259db9a-93eb-4019-95d3-d084618362bd")


def upgrade() -> None:
    op.add_column(
        "catalogue_presentation_groups",
        sa.Column("navigation_kind", sa.String(24), nullable=False, server_default="item_cohort"),
    )
    op.create_check_constraint(
        "ck_catalogue_presentation_groups_navigation_kind",
        "catalogue_presentation_groups",
        "navigation_kind IN ('item_cohort','manufacturer_children')",
    )
    op.create_table(
        "catalogue_presentation_group_manufacturers",
        sa.Column(
            "presentation_group_id",
            sa.UUID(),
            sa.ForeignKey("catalogue_presentation_groups.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "manufacturer_id",
            sa.UUID(),
            sa.ForeignKey("catalogue_manufacturers.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "presentation_group_id",
            "ordinal",
            name="uq_catalogue_presentation_group_manufacturers_order",
        ),
        sa.CheckConstraint("ordinal > 0", name="ck_catalogue_group_manufacturers_ordinal"),
    )
    op.create_index(
        "ix_catalogue_group_manufacturers_maker",
        "catalogue_presentation_group_manufacturers",
        ["manufacturer_id"],
    )
    for locale in ("en", "ru"):
        op.add_column(
            "catalogue_manufacturers", sa.Column("navigation_label_" + locale, sa.String(200))
        )
    op.add_column(
        "catalogue_series",
        sa.Column(
            "is_navigation_container", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    connection = op.get_bind()
    # Fail on a conflicting pre-existing key rather than silently adopting another editorial group.
    connection.execute(
        sa.text(
            "INSERT INTO catalogue_presentation_groups "
            "(id,key,display_name_en,display_name_ru,description_en,description_ru,"
            "editorial_state,published_at,navigation_kind,display_order) VALUES "
            "(:id,:key,'Soviet Factory Models','Советские заводские модели',"
            "'Factory-made miniatures from the Soviet period, with their original makers and the unified Soviet remakes catalogue.',"
            "'Заводские миниатюры советского периода. Внутри сохранены отдельные изготовители и единый каталог советских ремейков.',"
            "'published',CURRENT_TIMESTAMP,'manufacturer_children',10)"
        ),
        {"id": GROUP_ID, "key": GROUP_KEY},
    )
    for ordinal, member in enumerate(MEMBERS, 1):
        connection.execute(
            sa.text(
                "INSERT INTO catalogue_presentation_group_manufacturers "
                "(presentation_group_id,manufacturer_id,ordinal) "
                "SELECT :group_id,id,:ordinal FROM catalogue_manufacturers WHERE id=:maker"
            ),
            {"group_id": GROUP_ID, "maker": UUID(member), "ordinal": ordinal},
        )
    connection.execute(
        sa.text(
            "UPDATE catalogue_manufacturers SET navigation_label_ru='Киевская фабрика игрушек',"
            "navigation_label_en='Kyiv Toy Factory',"
            "display_name_ru='Киевская фабрика игрушек имени Ватутина',"
            "display_name_en='Kyiv Toy Factory named after Vatutin' WHERE id=:id"
        ),
        {"id": KYIV_ID},
    )
    connection.execute(
        sa.text(
            "UPDATE catalogue_series SET is_navigation_container=true "
            "WHERE id=:id AND manufacturer_id=:maker AND (normalized_name IN ('советские ремейки','soviet model remakes') OR display_name_ru='Советские ремейки')"
        ),
        {"id": REMAKES_SERIES_ID, "maker": REMAKES_ID},
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("DELETE FROM catalogue_presentation_groups WHERE id=:id AND key=:key"),
        {"id": GROUP_ID, "key": GROUP_KEY},
    )
    op.drop_column("catalogue_series", "is_navigation_container")
    for locale in ("en", "ru"):
        op.drop_column("catalogue_manufacturers", "navigation_label_" + locale)
    op.drop_table("catalogue_presentation_group_manufacturers")
    op.drop_constraint(
        "ck_catalogue_presentation_groups_navigation_kind",
        "catalogue_presentation_groups",
        type_="check",
    )
    op.drop_column("catalogue_presentation_groups", "navigation_kind")
