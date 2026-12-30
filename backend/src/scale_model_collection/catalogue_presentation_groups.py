"""Read-only virtual Catalogue groups backed by reviewed source manifests.

Presentation groups never replace Catalogue manufacturer, series, article, or provenance facts.
They only provide an exact, ordered browse projection for historical lineages that cannot be
represented truthfully by one ``CatalogueSeries`` row.
"""

from dataclasses import dataclass
from types import MappingProxyType
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.models import (
    CatalogueItem as DBCatalogueItem,
)
from scale_model_collection.models import (
    CatalogueManufacturer as DBCatalogueManufacturer,
)
from scale_model_collection.models import (
    CataloguePresentationGroup as DBCataloguePresentationGroup,
)
from scale_model_collection.models import (
    CataloguePresentationGroupItem as DBCataloguePresentationGroupItem,
)
from scale_model_collection.models import (
    CataloguePresentationGroupManufacturer as DBCataloguePresentationGroupManufacturer,
)
from scale_model_collection.models import CollectionItem

SARATOV_HISTORICAL_LINEAGE_V1 = "saratov-historical-lineage-v1"
PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI = "deagostini"
PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM = "nash-avtoprom"
PUBLIC_MANUFACTURER_GROUP_SARATOV = "saratov-lineage"
PUBLIC_MANUFACTURER_GROUPS = (
    PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
    PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
)


# Reviewed runtime metadata; the production image does not read repository reference files.
SOVIET_FACTORY_GROUP_KEY = "soviet-factory-models"
SOVIET_FACTORY_GROUP_ID = UUID("5e5d586f-aecf-5650-a8b4-770bfa81f76c")
SOVIET_FACTORY_MANUFACTURER_IDS = (
    UUID("4f9986d6-379d-44f9-bdf1-d9ef28e7b8c3"),
    UUID("341af179-ae8e-42fe-8385-0d87dab124c6"),
    UUID("714fc65d-3b48-49fd-8eb8-e01c71bcbf27"),
    UUID("77b11b5e-db2b-4a6f-9a8e-73cd880700ee"),
    UUID("0cbd4e34-f2d7-4578-928d-7b622bc43f23"),
    UUID("f4e9b9f8-5516-44b1-a555-d6871144e88b"),
    UUID("d5feefa5-97be-4b19-b330-735c578d6aef"),
    UUID("94dbeed7-1eb1-4b4e-9f52-69535dace5a8"),
    UUID("6bebc258-124e-4b5a-af88-3a6351ea5a06"),
    UUID("96c44123-4381-4e57-90c7-d30952afbde0"),
    UUID("03b4e264-e382-4da3-88c6-d8c62f3ba9e9"),
)


@dataclass(frozen=True, slots=True)
class CataloguePresentationGroup:
    key: str
    item_ids: tuple[UUID, ...]

    @property
    def ordinal_by_item_id(self) -> dict[UUID, int]:
        return {item_id: ordinal for ordinal, item_id in enumerate(self.item_ids, start=1)}


# Historical order is pinned to the 52 owner-approved relationships in
# reference/catalogue/saratov-complete-reviewed-cohort-v1.json: 39 numbered releases followed by
# 13 unnumbered releases. A parity test prevents this runtime-safe registry from drifting from the
# source manifest, which is intentionally not required inside the production image.
SARATOV_HISTORICAL_LINEAGE = CataloguePresentationGroup(
    key=SARATOV_HISTORICAL_LINEAGE_V1,
    item_ids=(
        UUID("b5cab3c2-412e-460e-accf-e8378aa629f2"),
        UUID("3aed2932-abcf-4024-9c92-7ea9457eac96"),
        UUID("0898b923-0941-49cf-95fe-582f4a3aac1e"),
        UUID("01606bcd-5316-481c-b1f4-a6794d1d3606"),
        UUID("205c8c0b-ae8a-4574-aec4-0cc7602a7bf3"),
        UUID("d1ebc6f4-8cd8-40e5-b7f5-6f77130c26d7"),
        UUID("cbffb2b6-feed-4a0a-8eca-b218b0460dca"),
        UUID("a349bb9a-6491-406f-b91e-a7ffb6778fd2"),
        UUID("aaedbab6-7533-4d26-827d-7312c9e98d43"),
        UUID("cfe445d8-a363-4d3f-b363-08e891fec263"),
        UUID("ab201d06-1a4d-4232-9360-4e37ef4a3646"),
        UUID("57f7aa6e-4f73-4065-b57e-3337055dc447"),
        UUID("8fbb247a-0763-4d26-9591-d9e58187fba0"),
        UUID("e0043d18-c72a-4bcb-a22f-f926ba51afbd"),
        UUID("3a09931a-9b95-44d8-8494-bedf32a4c0e4"),
        UUID("2ac92f8e-c15d-42f3-819a-dd954c1769af"),
        UUID("5073811c-2749-4c38-ab59-7e6561868966"),
        UUID("8bda3b30-b1ad-44dd-8489-fb0968468ffa"),
        UUID("e11a1fd9-c970-4bd4-8af3-9461d496f158"),
        UUID("bda9fc22-47f8-46c2-b592-976b3276321a"),
        UUID("260d118c-4fbb-443f-8488-a24228521e8e"),
        UUID("ae41602b-2597-4701-a7b4-d299d8d7e6b9"),
        UUID("ee5b337b-31d9-4624-ba45-e6627e65f5ec"),
        UUID("8e131fde-2401-4a1d-9f90-365809992471"),
        UUID("f41ada15-7af8-454f-a6d9-445ae3b0ce2a"),
        UUID("fd4d4632-062c-4d33-b85f-172013d6d452"),
        UUID("146c70fa-0249-4dbf-b397-39a56e52d218"),
        UUID("c547338c-e9aa-46a8-a7e4-4756af4518ab"),
        UUID("008b4200-ca9d-43d6-b213-3ba8bf4bb1fc"),
        UUID("cef586aa-4564-41b8-8b01-53b0b5be0c35"),
        UUID("893ca037-b9cd-47cd-bab9-9ab96851b6fe"),
        UUID("e231f01b-7312-4ccd-b19f-1d64d4ba7dcd"),
        UUID("7bb1393d-421d-4ea0-a57a-1d19f0766d80"),
        UUID("93ef9c89-1ff8-42a2-8fad-07849a91ccc1"),
        UUID("8cf75bb9-476f-4d5f-9c5b-99dd58ccb985"),
        UUID("b0297de1-2219-49c3-a95e-ba1206d7bf24"),
        UUID("cd88b9a4-8ac6-4f35-a850-faccb92958a7"),
        UUID("20db1c3f-a635-4aaf-9d60-bf2c1adad322"),
        UUID("ba387050-31a8-4cfc-8cfa-e0f47f8bb36f"),
        UUID("42a408dd-d1e5-446e-b5ef-1ba124792742"),
        UUID("0ffdb744-d5c8-4dd6-83e9-6b89f955e9c2"),
        UUID("ed4b6aef-7195-4c2c-b08e-70bbfee77205"),
        UUID("79c236b7-f960-49a2-9412-0902d0efab02"),
        UUID("7d72bd76-cdc3-4f3b-a40e-e4977c35e1ad"),
        UUID("2d9578ce-ec5f-441a-8920-baadc2fd9bfb"),
        UUID("0ab27105-e9b2-4142-8db1-8954a8aacf5b"),
        UUID("35a52b22-fb6e-4836-bc1f-23981cc677cb"),
        UUID("bc50596f-17b9-46da-9b8a-6f39e8ccde1d"),
        UUID("cf0a1f7e-f491-4acb-879c-e2e7893be652"),
        UUID("78076223-b06a-4464-bb43-9a223c9a3f93"),
        UUID("b965e337-b547-41b6-a107-556d5491ca0d"),
        UUID("fea677a9-ba02-4b3e-85f1-e602ba100650"),
    ),
)

CATALOGUE_PRESENTATION_GROUPS = MappingProxyType(
    {SARATOV_HISTORICAL_LINEAGE.key: SARATOV_HISTORICAL_LINEAGE}
)


def saratov_label(locale: str) -> str:
    return "Саратовская линия" if locale == "ru" else "Saratov line"


def saratov_description(locale: str) -> str:
    if locale == "ru":
        return (
            "В начале 1970-х саратовский «Тантал» выпустил первые «Москвичи» в масштабе 1:43. "
            "Позже серию пополнили «Жигули», «Волги», «Чайки» и «Руссо-Балты», а также модели "
            "РАФ и ЗИЛ. В Марксе выпуск продолжили «Радон», «Агат» и «Моссар» из группы «Инкотекс»."
        )
    return (
        "In the early 1970s, Tantal in Saratov made its first 1:43 scale Moskvich cars. "
        "The range grew to include Zhiguli, Volga, Chaika and Russo-Balt cars, as well as "
        "RAF and ZIL models. Production continued in the town of Marks at Radon, Agat and "
        "Mossar, part of the Incotex group."
    )


def public_saratov_item_ids() -> Select[tuple[UUID]]:
    """Only explicit published membership counts, including additions after the initial cohort."""
    return (
        select(DBCatalogueItem.id)
        .join(DBCatalogueManufacturer)
        .join(DBCataloguePresentationGroupItem)
        .join(DBCataloguePresentationGroup)
        .where(
            DBCatalogueItem.editorial_state == "published",
            DBCatalogueItem.merged_into_id.is_(None),
            DBCatalogueManufacturer.editorial_state == "published",
            DBCataloguePresentationGroup.editorial_state == "published",
            DBCataloguePresentationGroup.key == SARATOV_HISTORICAL_LINEAGE.key,
        )
        .correlate(None)
    )


# Hand-entered copies have no catalogue ID. A factory name alone is ambiguous.
# Limit this display hint to known factories and an exact published family name.
_SARATOV_FACTORIES = (
    "тантал",
    "по «тантал»",
    'по "тантал"',
    "tantal",
    "tantal production association",
    "радон",
    "radon",
    "агат",
    "agat",
    "агат-м",
    "agat-m",
    "моссар",
    "mossar",
    "инкотекс",
    "incotex",
    "саратовская линия",
    "saratov line",
)


def saratov_copy_predicate() -> ColumnElement[bool]:
    label = CollectionItem.model_manufacturer
    linked = (
        public_saratov_item_ids()
        .where(
            DBCatalogueItem.id == CollectionItem.catalogue_item_id,
            or_(
                label.is_(None),
                label.in_(("", saratov_label("en"), saratov_label("ru"))),
                label == DBCatalogueManufacturer.name,
                label == DBCatalogueManufacturer.display_name_en,
                label == DBCatalogueManufacturer.display_name_ru,
            ),
        )
        .correlate(CollectionItem)
    )
    name = func.lower(func.btrim(CollectionItem.name))
    manual = (
        public_saratov_item_ids()
        .where(
            or_(
                *(
                    name == func.lower(func.btrim(col))
                    for col in (
                        DBCatalogueItem.name,
                        DBCatalogueItem.display_name_ru,
                        DBCatalogueItem.display_name_en,
                    )
                )
            )
        )
        .correlate(CollectionItem)
    )
    return or_(
        linked.exists(),
        and_(
            CollectionItem.catalogue_item_id.is_(None),
            or_(CollectionItem.scale.is_(None), CollectionItem.scale.in_(("", "1:43"))),
            func.lower(func.btrim(label)).in_(_SARATOV_FACTORIES),
            manual.exists(),
        ),
    )


async def saratov_copy_ids(session: AsyncSession, copies: list[CollectionItem]) -> set[UUID]:
    """Evaluate the same display rule for an already owner-scoped batch."""
    if not copies:
        return set()
    return set(
        await session.scalars(
            select(CollectionItem.id).where(
                CollectionItem.owner_user_id == copies[0].owner_user_id,
                CollectionItem.id.in_([item.id for item in copies]),
                saratov_copy_predicate(),
            )
        )
    )


async def saratov_snapshot_labels(
    session: AsyncSession, item_ids: set[UUID]
) -> dict[UUID, set[str | None]]:
    """Recognise default snapshots in either language without rewriting private fields."""
    if not item_ids:
        return {}
    rows = await session.execute(
        select(DBCatalogueItem.id, DBCatalogueManufacturer)
        .join(DBCatalogueManufacturer)
        .where(DBCatalogueItem.id.in_(item_ids), DBCatalogueItem.id.in_(public_saratov_item_ids()))
    )
    return {
        item_id: {
            None,
            "",
            maker.name,
            maker.display_name_ru,
            maker.display_name_en,
            saratov_label("ru"),
            saratov_label("en"),
        }
        for item_id, maker in rows.tuples()
    }


async def public_navigation_groups(session: AsyncSession) -> list[DBCataloguePresentationGroup]:
    return list(
        (
            await session.scalars(
                select(DBCataloguePresentationGroup)
                .where(
                    DBCataloguePresentationGroup.navigation_kind == "manufacturer_children",
                    DBCataloguePresentationGroup.editorial_state == "published",
                )
                .order_by(
                    DBCataloguePresentationGroup.display_order, DBCataloguePresentationGroup.key
                )
            )
        ).all()
    )


async def public_manufacturer_group_keys(session: AsyncSession) -> tuple[str, ...]:
    return (
        *PUBLIC_MANUFACTURER_GROUPS,
        *(
            row.key
            for row in await public_navigation_groups(session)
            if row.key not in PUBLIC_MANUFACTURER_GROUPS
        ),
    )


async def public_manufacturer_group_predicate(
    session: AsyncSession, group_key: str
) -> ColumnElement[bool]:
    """Return the authoritative item predicate for a public Catalogue section."""

    if group_key == PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI:
        return DBCatalogueManufacturer.normalized_name == "deagostini"
    if group_key == PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM:
        return DBCatalogueManufacturer.normalized_name == "наш автопром"
    if group_key == PUBLIC_MANUFACTURER_GROUP_SARATOV:
        return DBCatalogueItem.id.in_(public_saratov_item_ids())
    from scale_model_collection.catalogue_manufacturer_scope import maker_scope_predicate

    maker_ids = list(
        (
            await session.scalars(
                select(DBCataloguePresentationGroupManufacturer.manufacturer_id)
                .join(DBCataloguePresentationGroup)
                .where(
                    DBCataloguePresentationGroup.key == group_key,
                    DBCataloguePresentationGroup.navigation_kind == "manufacturer_children",
                    DBCataloguePresentationGroup.editorial_state == "published",
                )
            )
        ).all()
    )
    return await maker_scope_predicate(session, maker_ids)
