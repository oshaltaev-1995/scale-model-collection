"""Live group editing leaves source taxonomy and earlier publications intact."""

import asyncio
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_content_revisions import (
    publish_item_scope_revisions,
    publish_scope_revision,
)
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    cohort_readiness,
    publish_cohort,
)
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    SARATOV_HISTORICAL_LINEAGE,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueContentRevision,
    CatalogueContentRevisionItem,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMediaCohortPublication,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSeries,
    User,
)

AUTHORING = "/api/v1/catalogue/authoring"
GROUPS = f"{AUTHORING}/presentation-groups"
KEY = SARATOV_HISTORICAL_LINEAGE.key
MEMBERS = f"{GROUPS}/{KEY}/items"
ITEMS = "/api/v1/catalogue/items"


async def _owner(client: AsyncClient, database: Database, settings: Settings) -> dict[str, str]:
    email = "group-owner@example.com"
    headers = await _register_verify_login(client, database, settings, email=email)
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == email))
        assert owner is not None
        owner.is_owner_admin = True
    return headers


@pytest.mark.integration
async def test_authoring_group_membership_orders_live_sections_and_preserves_snapshots(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _owner(client, database, settings)
    initial_ids = list(SARATOV_HISTORICAL_LINEAGE.item_ids)
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.is_owner_admin.is_(True)))
        assert owner is not None
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Saratov fixture maker")
        series = await service.create_series(maker.id, "Saratov source series")
        group = CataloguePresentationGroup(
            key=KEY,
            display_name_en="Saratov line",
            display_name_ru="Саратовская линия",
            editorial_state="published",
        )
        session.add(group)
        for ordinal, item_id in enumerate(initial_ids, 1):
            session.add(
                CatalogueItem(
                    id=item_id,
                    manufacturer_id=maker.id,
                    series_id=series.id,
                    name=f"Reviewed item {ordinal}",
                    normalized_name=f"reviewed item {ordinal}",
                    editorial_state="published",
                )
            )
        await session.flush()
        session.add_all(
            CataloguePresentationGroupItem(
                presentation_group_id=group.id, catalogue_item_id=item_id, ordinal=ordinal
            )
            for ordinal, item_id in enumerate(initial_ids, 1)
        )
        initial_revision = await publish_scope_revision(
            session, "presentation_group", KEY, owner.id
        )
        assert initial_revision is not None
        initial_revision_id = initial_revision.id
        maker_id, series_id = str(maker.id), str(series.id)

    async def public_items() -> list[str]:
        response = await client.get(
            ITEMS,
            params={"manufacturer_group": PUBLIC_MANUFACTURER_GROUP_SARATOV, "page_size": 100},
        )
        assert response.status_code == 200, response.text
        return [row["id"] for row in response.json()["items"]]

    assert await public_items() == list(map(str, initial_ids))
    create = {"manufacturer_id": maker_id, "series_id": series_id, "name": "Manually grouped"}
    rejected = await client.post(
        f"{AUTHORING}/items",
        headers=headers,
        json={**create, "presentation_group_key": "nonexistent"},
    )
    assert rejected.status_code == 404
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(CatalogueItem.id).where(CatalogueItem.normalized_name == "manually grouped")
            )
            is None
        )
    created = await client.post(
        f"{AUTHORING}/items", headers=headers, json={**create, "presentation_group_key": KEY}
    )
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    member_url = f"{MEMBERS}/{item_id}"

    drafts_page = await client.get(MEMBERS, params={"page": 3, "page_size": 24})
    assert drafts_page.status_code == 200, drafts_page.text
    draft_members = drafts_page.json()
    assert draft_members["total"] == 53
    assert len(draft_members["items"]) == 5
    assert draft_members["items"][-1] == {
        "id": item_id,
        "name": "Manually grouped",
        "editorial_state": "draft",
        "position": 53,
    }
    assert await public_items() == list(map(str, initial_ids))
    group_version = draft_members["group"]["lock_version"]
    already_member = await client.put(
        member_url, headers=headers, json={"expected_lock_version": group_version - 1}
    )
    assert already_member.status_code == 200, already_member.text
    assert already_member.json()["lock_version"] == group_version
    assert already_member.json()["member_position"] == 53

    published = await client.post(
        f"{AUTHORING}/items/{item_id}/publish",
        headers=headers,
        json={"expected_lock_version": created.json()["lock_version"]},
    )
    assert published.status_code == 200, published.text
    assert (await public_items())[-1] == item_id
    own_groups = (await client.get(GROUPS, params={"item_id": item_id})).json()
    assert len(own_groups) == 1
    assert own_groups[0]["member_position"] == 53
    assert own_groups[0]["lock_version"] > group_version
    current_version = own_groups[0]["lock_version"]

    moved = await client.put(
        member_url, headers=headers, json={"expected_lock_version": current_version, "position": 1}
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["member_position"] == 1
    assert (await public_items())[0] == item_id
    repeated = await client.put(
        member_url, headers=headers, json={"expected_lock_version": current_version, "position": 1}
    )
    assert repeated.status_code == 200
    assert repeated.json() == moved.json()
    stale = await client.put(
        f"{MEMBERS}/{initial_ids[-1]}",
        headers=headers,
        json={"expected_lock_version": current_version, "position": 1},
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_GROUP_VERSION_STALE"
    invalid_position = await client.put(
        member_url,
        headers=headers,
        json={"expected_lock_version": moved.json()["lock_version"], "position": 54},
    )
    assert invalid_position.status_code == 422
    assert invalid_position.json()["detail"]["code"] == "CATALOGUE_GROUP_POSITION_INVALID"

    # The same workflow handles historical members and newly authored members.
    first_id = str(initial_ids[0])
    removed = await client.delete(
        f"{MEMBERS}/{first_id}",
        headers=headers,
        params={"expected_lock_version": moved.json()["lock_version"]},
    )
    assert removed.status_code == 200, removed.text
    repeated_remove = await client.delete(
        f"{MEMBERS}/{first_id}",
        headers=headers,
        params={"expected_lock_version": moved.json()["lock_version"]},
    )
    assert repeated_remove.status_code == 200
    assert repeated_remove.json() == removed.json()
    assert removed.json()["item_count"] == 52
    assert first_id not in await public_items()
    detail = await client.get(f"{ITEMS}/{first_id}")
    assert detail.status_code == 200
    assert detail.json()["manufacturer"]["id"] == maker_id
    assert detail.json()["series"]["id"] == series_id
    assert detail.json()["catalogue_section"] is None
    group_count = (await client.get("/api/v1/catalogue/manufacturer-groups")).json()
    assert (
        next(
            group["item_count"]
            for group in group_count["items"]
            if group["key"] == PUBLIC_MANUFACTURER_GROUP_SARATOV
        )
        == 52
    )
    readded = await client.put(
        f"{MEMBERS}/{first_id}",
        headers=headers,
        json={"expected_lock_version": removed.json()["lock_version"], "position": 2},
    )
    assert readded.status_code == 200, readded.text
    assert readded.json()["item_count"] == 53
    assert (await public_items())[:2] == [item_id, first_id]

    # Competing mutations from the same version serialize at the group row.
    version = readded.json()["lock_version"]
    first_race, second_race = await asyncio.gather(
        client.put(
            member_url, headers=headers, json={"expected_lock_version": version, "position": 3}
        ),
        client.put(
            f"{MEMBERS}/{initial_ids[-1]}",
            headers=headers,
            json={"expected_lock_version": version, "position": 2},
        ),
    )
    assert sorted([first_race.status_code, second_race.status_code]) == [200, 409]

    async with database.sessions() as session:
        original = await session.get(CatalogueContentRevision, initial_revision_id)
        assert (
            original is not None and original.status == "superseded" and original.item_count == 52
        )
        original_ids = list(
            await session.scalars(
                select(CatalogueContentRevisionItem.catalogue_item_id)
                .where(CatalogueContentRevisionItem.revision_id == initial_revision_id)
                .order_by(CatalogueContentRevisionItem.ordinal)
            )
        )
        assert original_ids == initial_ids
        audit_rows = list(
            await session.scalars(
                select(AuditEvent).where(
                    AuditEvent.action == "catalogue.authoring.group_membership_changed",
                    AuditEvent.resource_id == group.id,
                )
            )
        )
        assert len(audit_rows) == 5

    # Removing a record from the Catalogue preserves its historical FK while
    # changing the live group count and invalidating obsolete position edits.
    withdrawn_id = initial_ids[-2]
    before_delete = (await client.get(MEMBERS)).json()["group"]
    current = (await client.get(f"{AUTHORING}/items/{withdrawn_id}")).json()
    withdrawn = await client.post(
        f"{AUTHORING}/items/{withdrawn_id}/delete",
        headers=headers,
        json={"expected_lock_version": current["lock_version"]},
    )
    assert withdrawn.status_code == 200, withdrawn.text
    after_delete = (await client.get(MEMBERS, params={"page_size": 100})).json()
    assert after_delete["total"] == 52
    assert after_delete["group"]["lock_version"] == before_delete["lock_version"] + 1
    assert str(withdrawn_id) not in [member["id"] for member in after_delete["items"]]
    assert str(withdrawn_id) not in await public_items()
    assert (
        await client.put(
            f"{MEMBERS}/{withdrawn_id}",
            headers=headers,
            json={"expected_lock_version": after_delete["group"]["lock_version"]},
        )
    ).status_code == 404
    remaining = after_delete["items"][-1]["id"]
    moved_after_delete = await client.put(
        f"{MEMBERS}/{remaining}",
        headers=headers,
        json={"expected_lock_version": after_delete["group"]["lock_version"], "position": 1},
    )
    assert moved_after_delete.status_code == 200, moved_after_delete.text
    assert (await public_items())[0] == remaining
    async with database.sessions() as session:
        group_id = await session.scalar(
            select(CataloguePresentationGroup.id).where(CataloguePresentationGroup.key == KEY)
        )
        assert (
            await session.get(CataloguePresentationGroupItem, (group_id, withdrawn_id)) is not None
        )


@pytest.mark.integration
async def test_group_membership_uses_owner_only_authorization(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    url = f"{MEMBERS}/{UUID(int=1)}"
    assert (await client.get(GROUPS)).status_code == 401
    assert (await client.put(url, json={"expected_lock_version": 1})).status_code == 401
    for email, reviewer in [
        ("group-collector@example.com", False),
        ("group-reviewer@example.com", True),
    ]:
        client.cookies.clear()
        headers = await _register_verify_login(client, database, settings, email=email)
        if reviewer:
            async with database.sessions.begin() as session:
                user = await session.scalar(select(User).where(User.email == email))
                assert user is not None
                user.is_catalogue_reviewer = True
        assert (await client.get(GROUPS)).status_code == 403
        assert (
            await client.put(url, headers=headers, json={"expected_lock_version": 1})
        ).status_code == 403
        assert (
            await client.delete(url, headers=headers, params={"expected_lock_version": 1})
        ).status_code == 403


@pytest.mark.integration
@pytest.mark.parametrize("scope_kind", ["presentation_group", "series", "manufacturer"])
async def test_cohort_publish_rechecks_membership_after_an_item_writer_commits(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
    scope_kind: str,
) -> None:
    client, database, settings = catalogue_context
    await _owner(client, database, settings)
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.is_owner_admin.is_(True)))
        assert owner is not None
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Concurrent cohort maker")
        series = await service.create_series(maker.id, "Concurrent series")
        item = await service.create_item(
            manufacturer_id=maker.id, series_id=series.id, name="Concurrent member"
        )
        group = CataloguePresentationGroup(
            key=KEY,
            display_name_en="Saratov line",
            display_name_ru="Саратовская линия",
            editorial_state="published",
        )
        session.add(group)
        await session.flush()
        session.add(
            CataloguePresentationGroupItem(
                presentation_group_id=group.id, catalogue_item_id=item.id, ordinal=1
            )
        )
        owner_id, item_id, series_id, maker_id = owner.id, item.id, series.id, maker.id
        scope_key = {
            "presentation_group": KEY,
            "series": str(series_id),
            "manufacturer": str(maker_id),
        }[scope_kind]
        expected = await cohort_readiness(session, scope_kind, scope_key)
        assert expected.item_ids == (item_id,)

    publisher_pid: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    async def publish() -> str:
        try:
            async with database.sessions.begin() as session:
                await session.execute(text("SET LOCAL lock_timeout = '5s'"))
                pid = await session.scalar(select(func.pg_backend_pid()))
                assert isinstance(pid, int)
                publisher_pid.set_result(pid)
                await publish_cohort(
                    session,
                    scope_kind=scope_kind,
                    scope_key=scope_key,
                    expected_readiness_fingerprint=expected.fingerprint,
                    publisher_user_id=owner_id,
                )
        except CatalogueIllustrationReviewError as exc:
            return exc.code
        raise AssertionError("Cohort publication accepted obsolete membership")

    publisher: asyncio.Task[str] | None = None
    try:
        async with database.sessions.begin() as writer:
            await writer.execute(text("SET LOCAL lock_timeout = '2s'"))
            target = await writer.get(CatalogueItem, item_id, with_for_update={"key_share": True})
            assert target is not None
            writer_pid = await writer.scalar(select(func.pg_backend_pid()))
            publisher = asyncio.create_task(publish())
            async with asyncio.timeout(3):
                pid = await publisher_pid
                for _ in range(200):
                    if writer_pid in (
                        await writer.scalar(select(func.pg_blocking_pids(pid))) or []
                    ):
                        break
                    await asyncio.sleep(0.01)
                else:
                    pytest.fail("Cohort publisher did not wait on the locked Catalogue item")

            # Follow the actual item writer order. A cohort transaction that
            # still holds its parent lock while waiting on the item blocks this.
            if scope_kind == "series":
                await writer.get(CatalogueSeries, series_id, with_for_update=True)
            if scope_kind in {"series", "manufacturer"}:
                await writer.get(CatalogueManufacturer, maker_id, with_for_update=True)
            target.editorial_state = "archived"
            await publish_item_scope_revisions(writer, target, owner_id)

        assert await publisher == "CATALOGUE_ILLUSTRATION_COHORT_STALE"
    finally:
        if publisher is not None and not publisher.done():
            publisher.cancel()
            await asyncio.gather(publisher, return_exceptions=True)

    async with database.sessions() as session:
        assert (await cohort_readiness(session, scope_kind, scope_key)).item_ids == ()
        assert (
            await session.scalar(
                select(CatalogueMediaCohortPublication.id).where(
                    CatalogueMediaCohortPublication.scope_kind == scope_kind,
                    CatalogueMediaCohortPublication.scope_key == scope_key,
                )
            )
            is None
        )


@pytest.mark.integration
async def test_group_details_and_public_order(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _owner(client, database, settings)
    names = {"display_name_en": "Trucks", "display_name_ru": "  Грузовики  "}
    bad = await client.post(GROUPS, headers=headers, json={**names, "display_name_ru": " "})
    assert bad.status_code == 422
    created = await client.post(GROUPS, headers=headers, json=names)
    assert created.status_code == 201
    group = created.json()
    key = group["key"]
    assert group["display_name_ru"] == "Грузовики" and group["item_count"] == 0
    assert (await client.get(ITEMS, params={"presentation_group": key})).json()["items"] == []
    update = {**names, "description_ru": "Грузовые автомобили", "expected_lock_version": 1}
    url = f"{GROUPS}/{key}"
    edited = await client.put(url, headers=headers, json=update)
    assert edited.json()["description_ru"] == update["description_ru"]
    assert (await client.put(url, headers=headers, json=update)).status_code == 409
    async with database.sessions.begin() as session:
        maker = await CatalogueMutationService(session).create_manufacturer("Workshop")
        rows = [
            CatalogueItem(
                manufacturer_id=maker.id, name=n, normalized_name=n, editorial_state="published"
            )
            for n in ("one", "two")
        ]
        session.add_all(rows)
        await session.flush()
        ids = [str(row.id) for row in rows]
    version = edited.json()["lock_version"]
    for i in [*ids, ids[1]]:
        body = {"expected_lock_version": version}
        if version == 4:
            body["position"] = 1
        member = await client.put(f"{url}/items/{i}", headers=headers, json=body)
        assert member.status_code == 200
        version = member.json()["lock_version"]
    public = (await client.get(ITEMS, params={"presentation_group": key})).json()
    assert [row["id"] for row in public["items"]] == ids[::-1]
    result = await client.request(
        "DELETE",
        f"{url}/items/{ids[1]}",
        headers=headers,
        params={"expected_lock_version": version},
        json={},
    )
    assert result.json()["item_count"] == 1
    assert (await client.get(ITEMS)).json()["total"] == 2

    lifecycle = f"{url}/lifecycle"
    version = result.json()["lock_version"]
    for action in ("archive", "restore", "archive", "delete"):
        stale = await client.post(
            lifecycle,
            headers=headers,
            json={"action": action, "expected_lock_version": version - 1},
        )
        assert stale.status_code == 409
        changed = await client.post(
            lifecycle, headers=headers, json={"action": action, "expected_lock_version": version}
        )
        assert changed.status_code == 204, changed.text
        version += 1
        groups = (await client.get(GROUPS)).json()
        assert any(row["key"] == key for row in groups) == (action == "restore")
        history = (await client.get(GROUPS, params={"include_archived": True})).json()
        assert any(row["key"] == key for row in history) == (action != "delete")
        assert {row["id"] for row in (await client.get(ITEMS)).json()["items"]} == set(ids)
        public_page = await client.get(ITEMS, params={"presentation_group": key})
        if action == "restore":
            assert [row["id"] for row in public_page.json()["items"]] == ids[:1]
        else:
            assert public_page.status_code == 422
        if action == "archive":
            current = (await client.get(f"{url}/items")).json()
            assert current["group"]["editorial_state"] == "archived"
            assert current["items"][0]["id"] == ids[0]
            assert (
                await client.put(
                    url, headers=headers, json={**update, "expected_lock_version": version}
                )
            ).status_code == 404
