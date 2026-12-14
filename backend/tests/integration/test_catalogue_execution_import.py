"""Owner imports publish exact evidence/colour pairs without modifying base or personal rows."""

from copy import deepcopy
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _catalogue_item,
    _jpeg,
    _submit,
)
from tests.unit.test_catalogue_execution_import_contract import manifest_payload

from scale_model_collection.catalogue_execution_import import (
    GROUP_KEY,
    ExecutionImportError,
    ExecutionImportManifest,
    apply_execution_import,
    preview_execution_import,
    review_execution_import_media,
)
from scale_model_collection.catalogue_executions import (
    colour_media_snapshot,
    record_colour_media_review,
)
from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_media_review import item_facts_fingerprint
from scale_model_collection.models import (
    AuditEvent,
    CatalogueColourMediaReview,
    CatalogueColourVariant,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSource,
    CatalogueSourceRecord,
    CatalogueVariant,
    Collection,
    CollectionItem,
    Media,
    WishlistItem,
)

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def prepared(context):
    headers, reviewer_headers, owner_id, _ = await _authenticate(context)
    _, _, database, _, _ = context
    item_id = await _catalogue_item(database, "Saratov exact import fixture")
    async with database.sessions.begin() as session:
        group = await session.scalar(
            select(CataloguePresentationGroup).where(CataloguePresentationGroup.key == GROUP_KEY)
        )
        if group is None:
            group = CataloguePresentationGroup(
                key=GROUP_KEY,
                display_name_ru="Саратовская линия",
                display_name_en="Saratov lineage",
                editorial_state="published",
            )
            session.add(group)
            await session.flush()
        session.add(
            CataloguePresentationGroupItem(
                presentation_group_id=group.id, catalogue_item_id=item_id, ordinal=1
            )
        )
        item = await session.get(CatalogueItem, item_id)
        fingerprint = item_facts_fingerprint(item).hex()
    payload = manifest_payload()
    payload["items"][0]["catalogue_item_id"] = str(item_id)
    payload["items"][0]["expected_base_facts_sha256"] = fingerprint
    execution = payload["items"][0]["executions"][0]
    execution["colours"].append(
        {
            "id": str(uuid4()),
            "key": "green",
            "name_ru": "Зелёный",
            "name_en": "Green",
            "display_order": 1,
        }
    )
    return payload, owner_id, headers, reviewer_headers


async def counts(database):
    async with database.sessions() as session:
        return [
            await session.scalar(select(func.count()).select_from(model))
            for model in (
                CatalogueSource,
                CatalogueIngestionBatch,
                CatalogueSourceRecord,
                CatalogueVariant,
                CatalogueColourVariant,
                CatalogueColourMediaReview,
                Collection,
            )
        ]


async def plan_for(database, model, owner):
    async with database.sessions.begin() as session:
        return await preview_execution_import(session, model, owner_user_id=owner)


@pytest.mark.integration
async def test_import_is_dry_run_first_idempotent_evidenced_and_preserves_base_links(
    catalogue_media_context,
):
    context = catalogue_media_context
    client, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    model = ExecutionImportManifest.model_validate(payload)
    initial = await counts(database)
    plan = await plan_for(database, model, owner)
    assert (plan.item_count, plan.execution_count, plan.colour_count, plan.media_count) == (
        1,
        1,
        2,
        0,
    )
    assert await counts(database) == initial
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    first = await counts(database)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    assert await counts(database) == first
    assert first[:6] == [1, 1, 1, 1, 2, 0]
    assert first[-1] == initial[-1]
    assert (await plan_for(database, model, owner)).fingerprint == plan.fingerprint
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, model.items[0].catalogue_item_id)
        assert item_facts_fingerprint(item).hex() == model.items[0].expected_base_facts_sha256
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "catalogue.execution_import.applied")
            )
            == 1
        )
    response = await client.get(
        f"/api/v1/catalogue/items/{model.items[0].catalogue_item_id}/executions",
        headers={"X-OMA-Locale": "en"},
    )
    assert response.status_code == 200
    rows = response.json()["items"]
    assert rows[0]["name"] == "Standard"
    assert [row["colour_key"] for row in rows[0]["colours"]] == ["red", "green"]
    assert all(row["image"] is None for row in rows[0]["colours"])


@pytest.mark.integration
@pytest.mark.parametrize("conflict", ["non_owner", "wrong_group", "base_changed", "wrong_plan"])
async def test_import_conflicts_fail_before_writing_evidence(catalogue_media_context, conflict):
    context = catalogue_media_context
    _, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    if conflict == "wrong_group":
        other = await _catalogue_item(database, "Unrelated maker model")
        async with database.sessions() as session:
            item = await session.get(CatalogueItem, other)
            payload["items"][0].update(
                catalogue_item_id=str(other),
                expected_base_facts_sha256=item_facts_fingerprint(item).hex(),
            )
    if conflict == "base_changed":
        payload["items"][0]["expected_base_facts_sha256"] = "0" * 64
    model = ExecutionImportManifest.model_validate(payload)
    before = await counts(database)
    with pytest.raises(ExecutionImportError):
        async with database.sessions.begin() as session:
            await apply_execution_import(
                session,
                model,
                owner_user_id=uuid4() if conflict == "non_owner" else owner,
                expected_fingerprint="0" * 64,
            )
    assert await counts(database) == before


@pytest.mark.integration
async def test_exact_preapproved_media_review_and_withdrawal_survive_import_replay(
    catalogue_media_context,
):
    context = catalogue_media_context
    client, reviewer, database, settings, storage = context
    payload, owner, headers, reviewer_headers = await prepared(context)
    item_id = UUID(payload["items"][0]["catalogue_item_id"])
    media_json = await _submit(client, database, settings, storage, headers, item_id, _jpeg("red"))
    # Normal pipeline approval is mandatory; importing cannot approve a pending upload.
    async with database.sessions() as session:
        media = await session.get(CatalogueMedia, UUID(media_json["id"]))
        checksum = media.content_sha256.hex()
    payload["items"][0]["executions"][0]["colours"][0]["media_sha256"] = checksum
    model = ExecutionImportManifest.model_validate(payload)
    with pytest.raises(ExecutionImportError, match="APPROVED_MEDIA"):
        await plan_for(database, model, owner)
    await _approve_candidate(reviewer, reviewer_headers, media_json)
    plan = await plan_for(database, model, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    async with database.sessions.begin() as session:
        assert (
            await review_execution_import_media(
                session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
            )
            == 1
        )
    async with database.sessions.begin() as session:
        assert (
            await review_execution_import_media(
                session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
            )
            == 0
        )
    path = f"/api/v1/catalogue/items/{item_id}/executions"
    colours = (await client.get(path)).json()["items"][0]["colours"]
    assert colours[0]["image"]["media_id"] == media_json["id"]
    assert colours[1]["image"] is None
    assert (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"] is None
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        execution = await session.get(CatalogueVariant, model.items[0].executions[0].id)
        colour = await session.get(
            CatalogueColourVariant, model.items[0].executions[0].colours[0].id
        )
        record = await session.get(CatalogueSourceRecord, execution.source_record_id)
        media = await session.get(CatalogueMedia, UUID(media_json["id"]))
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id == media.id
                )
            )
        )
        fingerprint = sha256_json(
            colour_media_snapshot(item, execution, colour, {record.id: record}, media, derivatives)
        )
        await record_colour_media_review(
            session,
            colour_variant_id=colour.id,
            catalogue_media_id=media.id,
            reviewer_user_id=owner,
            expected_fingerprint=fingerprint,
            decision="withdrawn",
        )
    with pytest.raises(ExecutionImportError, match="MEDIA_REVIEW_CONFLICT"):
        async with database.sessions.begin() as session:
            await review_execution_import_media(
                session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
            )
    assert (await client.get(path)).json()["items"][0]["colours"][0]["image"] is None


@pytest.mark.integration
async def test_existing_execution_uuid_cannot_be_retargeted_or_historical_facts_rewritten(
    catalogue_media_context,
):
    context = catalogue_media_context
    _, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    model = ExecutionImportManifest.model_validate(payload)
    plan = await plan_for(database, model, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    changed = deepcopy(payload)
    changed["items"][0]["executions"][0]["name_ru"] = "Подмена фактов"
    before = await counts(database)
    with pytest.raises(ExecutionImportError, match="EXECUTION_CONFLICT"):
        await plan_for(database, ExecutionImportManifest.model_validate(changed), owner)
    assert await counts(database) == before


@pytest.mark.integration
@pytest.mark.parametrize(
    "changed, expected",
    [
        ("owner", "EXECUTION_REVIEW_OWNER_REQUIRED"),
        ("media_target", "EXECUTION_MEDIA_TARGET_MISMATCH"),
        ("media_bytes", "EXECUTION_REVIEW_STALE"),
        ("base_facts", "EXECUTION_REVIEW_STALE"),
        ("colour_fact", "EXECUTION_REVIEW_STALE"),
        ("derivative", "EXECUTION_REVIEW_STALE"),
        ("source_review", "EXECUTION_REVIEW_NOT_ELIGIBLE"),
    ],
)
async def test_exact_colour_review_refreshes_cached_subject_media_and_evidence_under_locks(
    catalogue_media_context, changed, expected
):
    from tests.integration.test_catalogue_executions import _fingerprint, _seed

    from scale_model_collection.catalogue_executions import ExecutionReviewError
    from scale_model_collection.models import User

    context = catalogue_media_context
    _, _, database, _, _ = context
    ids = await _seed(context)
    original_fingerprint = await _fingerprint(database, ids)
    other_item = await _catalogue_item(database, "Distinct target for stale ownership test")
    async with database.sessions.begin() as cached:
        # Strong references keep the old values in SQLAlchemy's identity map.
        owner = await cached.get(User, ids["owner_id"])
        item = await cached.get(CatalogueItem, ids["item_id"])
        execution = await cached.get(CatalogueVariant, ids["execution_ids"][0])
        colour = await cached.get(CatalogueColourVariant, ids["colour_ids"][0])
        media = await cached.get(CatalogueMedia, ids["media_id"])
        evidence = await cached.get(CatalogueSourceRecord, ids["source_record_id"])
        derivatives = list(
            await cached.scalars(
                select(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id == media.id
                )
            )
        )
        assert owner and item and execution and colour and evidence and derivatives
        async with database.sessions.begin() as change:
            if changed == "owner":
                row = await change.get(User, owner.id)
                row.is_owner_admin = False
            elif changed == "media_target":
                row = await change.get(CatalogueMedia, media.id)
                row.catalogue_item_id = other_item
            elif changed == "media_bytes":
                row = await change.get(CatalogueMedia, media.id)
                row.content_sha256 = bytes.fromhex("1" * 64)
            elif changed == "base_facts":
                row = await change.get(CatalogueItem, item.id)
                row.display_name_ru = "Facts changed after review preview"
            elif changed == "colour_fact":
                row = await change.get(CatalogueColourVariant, colour.id)
                row.name_ru = "Changed colour"
            elif changed == "derivative":
                row = await change.get(CatalogueMediaDerivative, derivatives[0].id)
                row.width += 1
            else:
                row = await change.get(CatalogueSourceRecord, evidence.id)
                row.status = "needs_review"
        with pytest.raises(ExecutionReviewError, match=expected):
            await record_colour_media_review(
                cached,
                colour_variant_id=colour.id,
                catalogue_media_id=media.id,
                reviewer_user_id=owner.id,
                expected_fingerprint=original_fingerprint,
            )
    async with database.sessions() as observer:
        assert (
            await observer.scalar(select(func.count()).select_from(CatalogueColourMediaReview)) == 0
        )
        assert (
            await observer.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "catalogue.execution_colour.media_reviewed")
            )
            == 0
        )


@pytest.mark.integration
async def test_same_colour_key_in_two_executions_does_not_form_a_cross_product(
    catalogue_media_context,
):
    context = catalogue_media_context
    client, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    payload["items"][0]["executions"].append(
        {
            "id": str(uuid4()),
            "key": "taxi",
            "designation": "Такси",
            "execution_type": "decoration",
            "name_ru": "Такси",
            "name_en": "Taxi",
            "display_order": 1,
            "colours": [{"id": str(uuid4()), "key": "red", "name_ru": "Красный", "name_en": "Red"}],
        }
    )
    model = ExecutionImportManifest.model_validate(payload)
    plan = await plan_for(database, model, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    rows = (
        await client.get(f"/api/v1/catalogue/items/{model.items[0].catalogue_item_id}/executions")
    ).json()["items"]
    assert [[colour["colour_key"] for colour in row["colours"]] for row in rows] == [
        ["red", "green"],
        ["red"],
    ]
    async with database.sessions() as session:
        keys = set(await session.scalars(select(CatalogueColourVariant.source_fact_key)))
        assert keys == {"ordinary:red", "ordinary:green", "taxi:red"}


@pytest.mark.integration
async def test_later_reviewed_colour_appends_evidence_without_rewriting_existing_rows(
    catalogue_media_context,
):
    context = catalogue_media_context
    client, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    model = ExecutionImportManifest.model_validate(payload)
    first_plan = await plan_for(database, model, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=first_plan.fingerprint
        )
    async with database.sessions() as session:
        original_record = (
            await session.get(CatalogueVariant, model.items[0].executions[0].id)
        ).source_record_id
    payload["items"][0]["executions"][0]["colours"].append(
        {
            "id": str(uuid4()),
            "key": "blue",
            "name_ru": "Синий",
            "name_en": "Blue",
            "display_order": 2,
        }
    )
    extension = ExecutionImportManifest.model_validate(payload)
    second_plan = await plan_for(database, extension, owner)
    assert second_plan.fingerprint != first_plan.fingerprint
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, extension, owner_user_id=owner, expected_fingerprint=second_plan.fingerprint
        )
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, extension, owner_user_id=owner, expected_fingerprint=second_plan.fingerprint
        )
    async with database.sessions() as session:
        execution = await session.get(CatalogueVariant, model.items[0].executions[0].id)
        assert execution.source_record_id == original_record
        assert await session.scalar(select(func.count()).select_from(CatalogueSourceRecord)) == 2
        assert await session.scalar(select(func.count()).select_from(CatalogueColourVariant)) == 3
    rows = (
        await client.get(f"/api/v1/catalogue/items/{model.items[0].catalogue_item_id}/executions")
    ).json()["items"]
    assert [colour["colour_key"] for colour in rows[0]["colours"]] == ["red", "green", "blue"]


@pytest.mark.integration
async def test_execution_only_import_is_public_without_inventing_colours_or_personal_rows(
    catalogue_media_context,
):
    context = catalogue_media_context
    client, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    execution = payload["items"][0]["executions"][0]
    execution["colours"] = []
    execution["equipment_ru"] = "Подтверждённое исполнение; цвет кузова не установлен"
    execution["equipment_en"] = "Confirmed execution; body colour is unknown"
    # An empty reviewed list is intentional; omitted/null colour evidence is not.
    for missing in (True, False):
        invalid = deepcopy(payload)
        if missing:
            invalid["items"][0]["executions"][0].pop("colours")
        else:
            invalid["items"][0]["executions"][0]["colours"] = None
        with pytest.raises(ValidationError):
            ExecutionImportManifest.model_validate(invalid)
    model = ExecutionImportManifest.model_validate(payload)
    async with database.sessions() as session:
        untouched_models = (
            CatalogueMedia,
            CatalogueColourVariant,
            CatalogueColourMediaReview,
            Collection,
            CollectionItem,
            WishlistItem,
            Media,
        )
        before = [
            await session.scalar(select(func.count()).select_from(row)) for row in untouched_models
        ]
    plan = await plan_for(database, model, owner)
    assert (plan.execution_count, plan.colour_count, plan.media_count) == (1, 0, 0)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    async with database.sessions.begin() as session:
        assert (
            await review_execution_import_media(
                session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
            )
            == 0
        )
    path = f"/api/v1/catalogue/items/{model.items[0].catalogue_item_id}/executions"
    for locale, name, equipment in (
        ("ru", "Обычное", execution["equipment_ru"]),
        ("en", "Standard", execution["equipment_en"]),
    ):
        response = await client.get(path, headers={"X-OMA-Locale": locale})
        assert response.status_code == 200
        assert len(response.json()["items"]) == 1
        assert response.json()["has_more"] is False
        row = response.json()["items"][0]
        assert row["name"] == name
        assert row["equipment"] == equipment
        assert row["colours"] == []
    async with database.sessions() as session:
        after = [
            await session.scalar(select(func.count()).select_from(row)) for row in untouched_models
        ]
        assert after == before
        assert await session.scalar(select(func.count()).select_from(CatalogueVariant)) == 1
        item = await session.get(CatalogueItem, model.items[0].catalogue_item_id)
        assert item_facts_fingerprint(item).hex() == model.items[0].expected_base_facts_sha256


@pytest.mark.integration
@pytest.mark.parametrize("changed", ["source_disabled", "batch_failed"])
async def test_import_replay_refreshes_cached_source_and_batch(catalogue_media_context, changed):
    context = catalogue_media_context
    _, _, database, _, _ = context
    payload, owner, _, _ = await prepared(context)
    model = ExecutionImportManifest.model_validate(payload)
    plan = await plan_for(database, model, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
    before = await counts(database)
    async with database.sessions.begin() as cached:
        # Strong references retain stale values despite a concurrent committed change.
        source = await cached.scalar(
            select(CatalogueSource).where(CatalogueSource.source_key == model.source_key)
        )
        batch = await cached.scalar(select(CatalogueIngestionBatch))
        assert source.enabled and batch.status == "closed"
        async with database.sessions.begin() as change:
            if changed == "source_disabled":
                current = await change.get(CatalogueSource, source.id)
                current.enabled = False
            else:
                current_batch = await change.get(CatalogueIngestionBatch, batch.id)
                current_batch.status = "failed"
        assert source.enabled and batch.status == "closed"
        conflict = "SOURCE_CONFLICT" if changed == "source_disabled" else "BATCH_CONFLICT"
        with pytest.raises(ExecutionImportError, match=conflict):
            await apply_execution_import(
                cached, model, owner_user_id=owner, expected_fingerprint=plan.fingerprint
            )
    assert await counts(database) == before
