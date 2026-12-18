"""Persistent factory navigation preserves canonical items and legacy item cohorts."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_catalogue_group_authoring import _owner
from tests.integration.test_catalogue_ingestion import _batch, _source

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
    PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    SARATOV_HISTORICAL_LINEAGE,
)
from scale_model_collection.models import (
    CatalogueItem,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CataloguePresentationGroupManufacturer,
    CatalogueProductionAssignment,
    CatalogueSourceRecord,
)
from scale_model_collection.security import utcnow

ROOT = "/api/v1/catalogue"
KEY = "soviet-factory-models"


async def _assign_reviewed_production(
    database, *, source_key, item_id, maker_id, maker_name, role="assembled_by"
):
    source = await _source(database, key=source_key)
    batch = await _batch(database, source.id, f"{source_key}-batch")
    candidate = {
        "production_assignments": [
            {"source_fact_key": "assembly", "manufacturer": maker_name, "role": role}
        ]
    }
    async with database.sessions.begin() as session:
        record = CatalogueSourceRecord(
            id=uuid4(),
            batch_id=batch.id,
            source_id=source.id,
            source_record_key="shared",
            identity_kind="opaque",
            identity_stability="snapshot_only",
            raw_payload_json={"fixture": True},
            raw_record_sha256=sha256_json({"fixture": True}),
            candidate_json=candidate,
            candidate_sha256=sha256_json(candidate),
            reviewed_candidate_sha256=sha256_json(candidate),
            reviewed_at=utcnow(),
            status="applied",
            proposed_action="link",
            target_catalogue_item_id=item_id,
        )
        session.add(record)
        await session.flush()
        session.add(
            CatalogueProductionAssignment(
                catalogue_item_id=item_id,
                manufacturer_id=maker_id,
                role=role,
                source_record_id=record.id,
                source_fact_key="assembly",
            )
        )
        return record.id


@pytest.mark.integration
@pytest.mark.parametrize(
    "group_key",
    [
        PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
        PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
        PUBLIC_MANUFACTURER_GROUP_SARATOV,
        KEY,
    ],
)
async def test_illustration_review_queue_filters_legacy_and_dynamic_groups(
    catalogue_context,  # noqa: F811
    group_key,
):
    client, database, settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        deagostini = await service.create_manufacturer("DeAgostini")
        nap = await service.create_manufacturer("Наш Автопром")
        historical = await service.create_manufacturer("Historical maker")
        factory = await service.create_manufacturer("Factory")
        outside = await service.create_manufacturer("Outside maker")
        by_maker = {}
        for maker in (deagostini, nap, historical, factory, outside):
            by_maker[maker.id] = {
                str((await service.create_item(manufacturer_id=maker.id, name=f"Model {n}")).id)
                for n in (1, 2)
            }
        history = CataloguePresentationGroup(
            key=SARATOV_HISTORICAL_LINEAGE.key,
            display_name_ru="Саратовская линия",
            display_name_en="Saratov Lineage",
            editorial_state="published",
        )
        dynamic = CataloguePresentationGroup(
            key=KEY,
            display_name_ru="Советские заводские модели",
            display_name_en="Soviet Factory Models",
            navigation_kind="manufacturer_children",
            editorial_state="published",
        )
        session.add_all([history, dynamic])
        await session.flush()
        session.add(
            CataloguePresentationGroupManufacturer(
                presentation_group_id=dynamic.id, manufacturer_id=factory.id, ordinal=1
            )
        )
        for ordinal, item_id in enumerate(sorted(by_maker[historical.id]), start=1):
            session.add(
                CataloguePresentationGroupItem(
                    presentation_group_id=history.id,
                    catalogue_item_id=UUID(item_id),
                    ordinal=ordinal,
                )
            )
        expected = {
            PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI: by_maker[deagostini.id],
            PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM: by_maker[nap.id],
            PUBLIC_MANUFACTURER_GROUP_SARATOV: by_maker[historical.id],
            KEY: by_maker[factory.id],
        }[group_key]
    headers = await _owner(client, database, settings)
    response = await client.get(
        ROOT + "/review/illustrations/items",
        params={"manufacturer_group": group_key},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert {row["id"] for row in response.json()["items"]} == expected
    assert response.json()["total"] == 2
    assert response.json()["summary"]["item_count"] == 2
    assert response.json()["summary"]["no_image_count"] == 2
    page = await client.get(
        ROOT + "/review/illustrations/items",
        params={"manufacturer_group": group_key, "page_size": 1, "page": 2},
        headers=headers,
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 2 and len(page.json()["items"]) == 1
    assert page.json()["items"][0]["id"] in expected


@pytest.mark.integration
async def test_illustration_review_queue_rejects_unknown_or_unpublished_group(
    catalogue_context,  # noqa: F811
):
    client, database, settings = catalogue_context
    async with database.sessions.begin() as session:
        session.add(
            CataloguePresentationGroup(
                key="draft-factory-review",
                display_name_ru="Черновик",
                display_name_en="Draft",
                navigation_kind="manufacturer_children",
                editorial_state="draft",
            )
        )
    headers = await _owner(client, database, settings)
    for group_key in ("unknown", "draft-factory-review"):
        response = await client.get(
            ROOT + "/review/illustrations/items",
            params={"manufacturer_group": group_key},
            headers=headers,
        )
        assert response.status_code == 422, response.text
        assert response.json()["detail"]["code"] == "CATALOGUE_MANUFACTURER_GROUP_INVALID"


@pytest.mark.integration
async def test_factory_children_counts_and_evidenced_shared_items(catalogue_context):  # noqa: F811
    client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        primary = await service.create_manufacturer("Primary historical maker")
        factory = await service.create_manufacturer("Factory")
        other = await service.create_manufacturer("Other maker")
        empty = await service.create_manufacturer("Empty member")
        container = await service.create_series(primary.id, "Historical import container")
        container.is_navigation_container = True
        item = await service.create_item(
            manufacturer_id=primary.id, series_id=container.id, name="Shared model"
        )
        normal = await service.create_item(manufacturer_id=factory.id, name="Factory model")
        outside = await service.create_item(manufacturer_id=other.id, name="Outside model")
        factory.navigation_label_ru = "Коротко"
        group = CataloguePresentationGroup(
            key=KEY,
            display_name_ru="Советские заводские модели",
            display_name_en="Soviet Factory Models",
            navigation_kind="manufacturer_children",
            editorial_state="published",
        )
        # A normal item cohort must not accidentally hide its source maker from the root index.
        history = CataloguePresentationGroup(
            key="ordinary-item-cohort",
            display_name_ru="История",
            display_name_en="History",
            editorial_state="published",
        )
        session.add_all([group, history])
        await session.flush()
        session.add_all(
            [
                CataloguePresentationGroupManufacturer(
                    presentation_group_id=group.id, manufacturer_id=factory.id, ordinal=1
                ),
                CataloguePresentationGroupManufacturer(
                    presentation_group_id=group.id, manufacturer_id=primary.id, ordinal=2
                ),
                CataloguePresentationGroupManufacturer(
                    presentation_group_id=group.id, manufacturer_id=empty.id, ordinal=3
                ),
                CataloguePresentationGroupItem(
                    presentation_group_id=history.id, catalogue_item_id=outside.id, ordinal=1
                ),
            ]
        )
        ids = {
            "factory": factory.id,
            "primary": primary.id,
            "outside": outside.id,
            "other": other.id,
            "item": item.id,
            "normal": normal.id,
            "container": container.id,
            "group": group.id,
        }
    record_id = await _assign_reviewed_production(
        database,
        source_key="factory-navigation",
        item_id=ids["item"],
        maker_id=ids["factory"],
        maker_name="Factory",
    )
    groups = (
        await client.get(ROOT + "/manufacturer-groups", headers={"X-OMA-Locale": "ru"})
    ).json()
    group = next(row for row in groups["items"] if row["key"] == KEY)
    assert group["display_name"] == "Советские заводские модели"
    assert group["item_count"] == 2  # shared item has primary and assembly members, counted once
    assert group["manufacturer_count"] == 2 and group["series_count"] == 0
    children = (
        await client.get(
            ROOT + f"/manufacturer-groups/{KEY}/manufacturers", headers={"X-OMA-Locale": "ru"}
        )
    ).json()
    assert [row["id"] for row in children["items"]] == [str(ids["factory"]), str(ids["primary"])]
    assert (
        children["items"][0]["item_count"] == 2
        and children["items"][0]["navigation_label"] == "Коротко"
    )
    roots = (await client.get(ROOT + "/manufacturers")).json()["items"]
    assert str(ids["factory"]) not in {row["id"] for row in roots}
    assert str(ids["other"]) in {row["id"] for row in roots}
    scoped = (
        await client.get(ROOT + "/items", params={"manufacturer_id": str(ids["factory"])})
    ).json()
    assert {row["id"] for row in scoped["items"]} == {str(ids["item"]), str(ids["normal"])}
    shared = next(row for row in scoped["items"] if row["id"] == str(ids["item"]))
    assert shared["manufacturer"]["id"] == str(ids["primary"]) and shared["series"] is None
    assert (await client.get(ROOT + f"/manufacturers/{ids['factory']}")).json()["item_count"] == 2
    assert (await client.get(ROOT + f"/manufacturers/{ids['primary']}")).json()["series"] == []
    assert (await client.get(ROOT + "/series")).json()["total"] == 0
    assert (
        await client.get(ROOT + "/items", params={"manufacturer_group": "unknown"})
    ).status_code == 422
    assert (
        await client.get(
            ROOT + f"/manufacturer-groups/{KEY}/manufacturers", params={"page_size": 1}
        )
    ).json()["total"] == 2
    # Shared items whose primary maker is outside the group count once and do not add a child.
    async with database.sessions.begin() as session:
        membership = await session.get(
            CataloguePresentationGroupManufacturer, (ids["group"], ids["primary"])
        )
        await session.delete(membership)
    groups = (await client.get(ROOT + "/manufacturer-groups")).json()["items"]
    group = next(row for row in groups if row["key"] == KEY)
    assert group["item_count"] == 2 and group["manufacturer_count"] == 1
    # An assignment-only factory remains a nonempty child by exact evidence.
    async with database.sessions.begin() as session:
        own_item = await session.get(CatalogueItem, ids["normal"])
        own_item.editorial_state = "draft"
    children = (await client.get(ROOT + f"/manufacturer-groups/{KEY}/manufacturers")).json()
    assert children["total"] == 1 and children["items"][0]["item_count"] == 1
    # Source withdrawal is reflected on the next request, without rewriting the base identity.
    async with database.sessions.begin() as session:
        record = await session.get(CatalogueSourceRecord, record_id)
        record.status = "rejected"
    assert (await client.get(ROOT + f"/manufacturers/{ids['factory']}")).json()["item_count"] == 0
    assert (await client.get(ROOT + f"/manufacturer-groups/{KEY}/manufacturers")).json()[
        "total"
    ] == 0
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, ids["item"])
        assert item.manufacturer_id == ids["primary"] and item.series_id == ids["container"]
        assert (
            await session.scalar(
                select(CataloguePresentationGroupItem.catalogue_item_id).where(
                    CataloguePresentationGroupItem.catalogue_item_id == ids["outside"]
                )
            )
            == ids["outside"]
        )


@pytest.mark.integration
async def test_saratov_only_assembly_maker_stays_in_saratov_navigation(catalogue_context):  # noqa: F811
    client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        primary = await service.create_manufacturer("Agat")
        assembler = await service.create_manufacturer("Mossar")
        model = await service.create_item(manufacturer_id=primary.id, name="GAZelle")
        group = CataloguePresentationGroup(
            key=SARATOV_HISTORICAL_LINEAGE.key,
            display_name_ru="Саратовская линия",
            display_name_en="Saratov Lineage",
            editorial_state="published",
        )
        session.add(group)
        await session.flush()
        session.add(
            CataloguePresentationGroupItem(
                presentation_group_id=group.id, catalogue_item_id=model.id, ordinal=1
            )
        )
    await _assign_reviewed_production(
        database,
        source_key="saratov-navigation",
        item_id=model.id,
        maker_id=assembler.id,
        maker_name=assembler.name,
    )

    roots = (await client.get(ROOT + "/manufacturers")).json()
    assert roots["total"] == 0
    overview = (await client.get(ROOT + "/overview")).json()
    assert overview["manufacturer_count"] == 0 and overview["item_count"] == 1
    for maker in (primary, assembler):
        direct = (await client.get(ROOT + f"/manufacturers/{maker.id}")).json()
        assert direct["item_count"] == 1
        assert direct["manufacturer"]["id"] == str(maker.id)
        assert direct["public_section_key"] == PUBLIC_MANUFACTURER_GROUP_SARATOV
    shared = (
        await client.get(ROOT + "/items", params={"manufacturer_id": str(assembler.id)})
    ).json()
    assert [row["id"] for row in shared["items"]] == [str(model.id)]
    assert shared["items"][0]["manufacturer"]["id"] == str(primary.id)
    saratov = (
        await client.get(
            ROOT + "/items", params={"manufacturer_group": PUBLIC_MANUFACTURER_GROUP_SARATOV}
        )
    ).json()
    assert [row["id"] for row in saratov["items"]] == [str(model.id)]

    # The same assembly evidence can populate an independent maker outside the public group.
    async with database.sessions.begin() as session:
        membership = await session.get(CataloguePresentationGroupItem, (group.id, model.id))
        await session.delete(membership)
    roots = (await client.get(ROOT + "/manufacturers")).json()
    assert {row["id"] for row in roots["items"]} == {str(primary.id), str(assembler.id)}
    overview = (await client.get(ROOT + "/overview")).json()
    assert overview["manufacturer_count"] == 2 and overview["item_count"] == 1
    for maker in (primary, assembler):
        direct = (await client.get(ROOT + f"/manufacturers/{maker.id}")).json()
        assert direct["public_section_key"] is None


@pytest.mark.integration
async def test_saratov_shared_models_keep_curated_factory_maker_page(catalogue_context):  # noqa: F811
    client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        primary = await service.create_manufacturer("Тантал")
        factory = await service.create_manufacturer("УАЗ")
        models = [
            await service.create_item(manufacturer_id=primary.id, name=name)
            for name in ("УАЗ-469", "УАЗ-452В", "Другая саратовская модель")
        ]
        lineage = CataloguePresentationGroup(
            key=SARATOV_HISTORICAL_LINEAGE.key,
            display_name_ru="Саратовская линия",
            display_name_en="Saratov Lineage",
            editorial_state="published",
        )
        factories = CataloguePresentationGroup(
            key=KEY,
            display_name_ru="Советские заводские модели",
            display_name_en="Soviet Factory Models",
            navigation_kind="manufacturer_children",
            editorial_state="published",
        )
        session.add_all([lineage, factories])
        await session.flush()
        session.add(
            CataloguePresentationGroupManufacturer(
                presentation_group_id=factories.id, manufacturer_id=factory.id, ordinal=1
            )
        )
        session.add_all(
            CataloguePresentationGroupItem(
                presentation_group_id=lineage.id, catalogue_item_id=model.id, ordinal=ordinal
            )
            for ordinal, model in enumerate(models, start=1)
        )

    for ordinal, model in enumerate(models[:2], start=1):
        await _assign_reviewed_production(
            database,
            source_key=f"uaz-factory-{ordinal}",
            item_id=model.id,
            maker_id=factory.id,
            maker_name=factory.name,
            role="produced_by",
        )

    children = (await client.get(ROOT + f"/manufacturer-groups/{KEY}/manufacturers")).json()
    assert [(row["id"], row["item_count"]) for row in children["items"]] == [(str(factory.id), 2)]
    for locale in ("ru", "en"):
        detail = (
            await client.get(
                ROOT + f"/manufacturers/{factory.id}", headers={"X-OMA-Locale": locale}
            )
        ).json()
        assert detail["manufacturer"]["id"] == str(factory.id)
        assert detail["item_count"] == 2
        assert detail["public_section_key"] is None
    scoped = (await client.get(ROOT + "/items", params={"manufacturer_id": str(factory.id)})).json()
    assert {row["id"] for row in scoped["items"]} == {str(model.id) for model in models[:2]}
    assert {row["manufacturer"]["id"] for row in scoped["items"]} == {str(primary.id)}
    legacy = (await client.get(ROOT + f"/manufacturers/{primary.id}")).json()
    assert legacy["public_section_key"] == PUBLIC_MANUFACTURER_GROUP_SARATOV


@pytest.mark.integration
async def test_dynamic_group_logo_target_remains_owner_only_and_localized(catalogue_context):  # noqa: F811
    client, database, settings = catalogue_context
    async with database.sessions.begin() as session:
        session.add(
            CataloguePresentationGroup(
                key=KEY,
                display_name_ru="Советские заводские модели",
                display_name_en="Soviet Factory Models",
                navigation_kind="manufacturer_children",
                editorial_state="published",
            )
        )
    path = ROOT + f"/logos/targets/manufacturer_group/{KEY}"
    assert (await client.get(path)).status_code == 401
    await _owner(client, database, settings)
    for locale, label in [("ru", "Советские заводские модели"), ("en", "Soviet Factory Models")]:
        response = await client.get(path, headers={"X-OMA-Locale": locale})
        assert response.status_code == 200 and response.json()["target"]["label"] == label
        search = await client.get(
            ROOT + "/logos/targets",
            params={"target_kind": "manufacturer_group", "q": label},
            headers={"X-OMA-Locale": locale},
        )
        assert any(row["key"] == KEY for row in search.json()["items"])
