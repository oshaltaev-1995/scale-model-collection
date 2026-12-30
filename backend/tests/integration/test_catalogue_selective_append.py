"""A reviewed new maker appends into nonempty state, never restoring over users."""

from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_catalogue_media import _authenticate, _catalogue_item
from tests.integration.test_p2_3a_migration import _alembic
from tests.schema_head import EXPECTED_RELEASE_SCHEMA_HEAD
from tests.unit.test_catalogue_selective_append_contract import bundle_payload

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_selective_append import (
    SelectiveAppendBundle,
    SelectiveAppendError,
    apply_append,
    preview_append,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueItem,
    CatalogueManufacturer,
    Collection,
    User,
)

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def prepared(context):
    _, _, owner, _ = await _authenticate(context)
    _, _, db, _, _ = context
    unrelated = await _catalogue_item(db, "Unrelated protected release")
    async with db.sessions.begin() as s:
        scale = await CatalogueMutationService(s).resolve_or_create_scale(43)
        scale_id = str(scale.id)
    payload = bundle_payload()
    payload["target_revision"] = EXPECTED_RELEASE_SCHEMA_HEAD
    payload["rows"]["catalogue_manufacturers"][0].update(
        navigation_label_ru=None, navigation_label_en=None
    )
    payload["rows"]["catalogue_items"][0]["scale_id"] = scale_id
    payload["references"] = [
        {
            "table": "catalogue_scales",
            "values": {"id": scale_id, "denominator": 43, "display_name": "1:43"},
        }
    ]
    payload["rows"]["catalogue_sources"][0]["source_key"] += (
        "." + payload["rows"]["catalogue_sources"][0]["id"]
    )
    return payload, owner, unrelated


async def plan(db, bundle, owner):
    async with db.sessions() as s:
        return await preview_append(s, bundle, owner_id=owner)


async def protected(db, unrelated):
    async with db.sessions() as s:
        result = {
            name: await s.scalar(
                text(
                    "SELECT md5(coalesce(string_agg(to_jsonb(t)::text,'' ORDER BY id),'')) FROM "  # noqa: S608 - fixed test table names only.
                    + name
                    + " t"
                )
            )
            for name in (
                "users",
                "sessions",
                "collections",
                "collection_items",
                "wishlist_items",
                "media",
            )
        }
        row = (
            await s.execute(
                text("SELECT to_jsonb(t) FROM catalogue_items t WHERE id=:id"), {"id": unrelated}
            )
        ).scalar_one()
        return result, row


@pytest.mark.integration
async def test_append_nonempty_target_preserves_ids_personal_data_and_is_receipt_idempotent(
    catalogue_media_context,
):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, unrelated = await prepared(catalogue_media_context)
    bundle = SelectiveAppendBundle.model_validate(payload)
    before = await protected(db, unrelated)
    # A supported historical target is still invalid against the current database.
    stale = SelectiveAppendBundle.model_validate({**payload, "target_revision": "20261223_0089"})
    with pytest.raises(SelectiveAppendError, match="APPEND_TARGET_SCHEMA_CHANGED"):
        await plan(db, stale, owner)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    assert await protected(db, unrelated) == before
    async with db.sessions() as s:
        item = await s.get(CatalogueItem, next(iter(bundle.sku_to_item_id.values())))
        assert item.article_number == "1001KIT" and item.manufacturer_id == bundle.manufacturer_id
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 2
        receipt = await s.scalar(
            select(AuditEvent).where(AuditEvent.action == "catalogue.selective_append.applied")
        )
        assert (
            receipt.actor_user_id == owner
            and receipt.metadata_json["historical_actor_foreign_keys_scrubbed"]
        )
        assert await s.scalar(select(func.count()).select_from(Collection)) == 2
    replay = await plan(db, bundle, owner)
    assert replay.already_applied and replay.plan_sha256 == proposed.plan_sha256
    async with db.sessions.begin() as s:
        await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    async with db.sessions() as s:
        assert (
            await s.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "catalogue.selective_append.applied")
            )
            == 1
        )
    assert await protected(db, unrelated) == before


@pytest.mark.integration
@pytest.mark.parametrize(
    "bad",
    [
        "uuid_collision",
        "reference_changed",
        "foreign_source",
        "stale_source",
        "source_identity",
        "inactive_owner",
        "wrong_plan",
    ],
)
async def test_append_fails_closed_before_writes(catalogue_media_context, bad):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, unrelated = await prepared(catalogue_media_context)
    if bad == "uuid_collision":
        payload["manufacturer_id"] = str(await _maker_id(db, unrelated))
        payload["rows"]["catalogue_manufacturers"][0]["id"] = payload["manufacturer_id"]
        payload["rows"]["catalogue_items"][0]["manufacturer_id"] = payload["manufacturer_id"]
    elif bad == "reference_changed":
        payload["references"][0]["values"]["display_name"] = "Wrong reference label"
    elif bad == "foreign_source":
        payload["rows"]["catalogue_source_records"][0]["source_id"] = str(uuid4())
    elif bad == "stale_source":
        payload["rows"]["catalogue_source_records"][0]["candidate_json"]["name"] = (
            "Unreviewed source change"
        )
    elif bad == "source_identity":
        from scale_model_collection.catalogue_ingestion import sha256_json

        row = payload["rows"]["catalogue_source_records"][0]
        row["candidate_json"]["article_number"] = "1001AVD"
        row["candidate_sha256"] = row["reviewed_candidate_sha256"] = {
            "hex": sha256_json(row["candidate_json"]).hex()
        }
    elif bad == "inactive_owner":
        async with db.sessions.begin() as s:
            (await s.get(User, owner)).is_owner_admin = False
    bundle = SelectiveAppendBundle.model_validate(payload)
    before = await protected(db, unrelated)
    with pytest.raises(SelectiveAppendError):
        proposed = await plan(db, bundle, owner)
        async with db.sessions.begin() as s:
            await apply_append(
                s,
                bundle,
                owner_id=owner,
                expected_plan_sha256="0" * 64 if bad == "wrong_plan" else proposed.plan_sha256,
            )
    assert await protected(db, unrelated) == before
    async with db.sessions() as s:
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 1


async def _maker_id(db, item_id):
    async with db.sessions() as s:
        return (await s.get(CatalogueItem, item_id)).manufacturer_id


@pytest.mark.integration
async def test_late_constraint_failure_rolls_back_whole_append(catalogue_media_context):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, unrelated = await prepared(catalogue_media_context)
    payload["rows"]["catalogue_aliases"] = [
        {
            "id": str(uuid4()),
            "catalogue_item_id": next(iter(payload["sku_to_item_id"].values())),
            "value": "",
            "normalized_value": "invalid-late-fixture",
        }
    ]
    bundle = SelectiveAppendBundle.model_validate(payload)
    proposed = await plan(db, bundle, owner)
    before = await protected(db, unrelated)
    with pytest.raises(IntegrityError):
        async with db.sessions.begin() as s:
            await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    assert await protected(db, unrelated) == before
    async with db.sessions() as s:
        assert (
            await s.scalar(
                select(CatalogueManufacturer.id).where(
                    CatalogueManufacturer.normalized_name == "avd models"
                )
            )
            is None
        )
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 1


@pytest.mark.integration
async def test_retry_cannot_adopt_changed_imported_rows_or_forged_receipt(catalogue_media_context):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, _ = await prepared(catalogue_media_context)
    payload["rows"]["catalogue_items"][0]["display_name_en"] = None
    bundle = SelectiveAppendBundle.model_validate(payload)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    async with db.sessions.begin() as s:
        (
            await s.get(CatalogueItem, next(iter(bundle.sku_to_item_id.values())))
        ).display_name_en = "Later legitimate Owner edit"
    with pytest.raises(SelectiveAppendError, match="IMPORTED_ROW_CHANGED"):
        await plan(db, bundle, owner)


@pytest.mark.integration
async def test_planned_target_change_requires_fresh_plan(catalogue_media_context):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, unrelated = await prepared(catalogue_media_context)
    bundle = SelectiveAppendBundle.model_validate(payload)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        (await s.get(CatalogueItem, unrelated)).description_en = "Legitimate intervening edit"
    with pytest.raises(SelectiveAppendError, match="APPEND_PLAN_CHANGED"):
        async with db.sessions.begin() as s:
            await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    updated = await plan(db, bundle, owner)
    assert updated.target_state_sha256 != proposed.target_state_sha256
    async with db.sessions() as s:
        assert (
            await s.get(CatalogueItem, unrelated)
        ).description_en == "Legitimate intervening edit"
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 1


def add_unpublished_sources(payload):
    from copy import deepcopy

    from scale_model_collection.catalogue_ingestion import sha256_json

    payload["unpublished_source_skus"] = ["1075KIT", "1376AVD"]
    for sku in payload["unpublished_source_skus"]:
        row = deepcopy(payload["rows"]["catalogue_source_records"][0])
        row.update(
            id=str(uuid4()),
            source_record_key="AVD-R-" + sku,
            external_key=sku,
            status="needs_review",
            proposed_action="none",
            target_catalogue_item_id=None,
            reviewed_at=None,
            applied_at=None,
            reviewed_candidate_sha256=None,
        )
        row["candidate_json"]["article_number"] = sku
        row["candidate_json"]["name"] = "Unresolved kit " + sku
        row["candidate_sha256"] = {"hex": sha256_json(row["candidate_json"]).hex()}
        payload["rows"]["catalogue_source_records"].append(row)
    return payload


@pytest.mark.integration
async def test_unpublished_sources_remain_unreviewed_without_items(catalogue_media_context):
    from scale_model_collection.models import CatalogueSourceRecord

    _, _, db, _, _ = catalogue_media_context
    payload, owner, _ = await prepared(catalogue_media_context)
    bundle = SelectiveAppendBundle.model_validate(add_unpublished_sources(payload))
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await apply_append(s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256)
    async with db.sessions() as s:
        held = (
            await s.scalars(
                select(CatalogueSourceRecord).where(
                    CatalogueSourceRecord.external_key.in_(["1075KIT", "1376AVD"])
                )
            )
        ).all()
        assert len(held) == 2
        for row in held:
            assert row.status == "needs_review"
            assert row.target_catalogue_item_id is None and row.reviewed_at is None
            assert row.applied_at is None and row.reviewed_candidate_sha256 is None
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 2


@pytest.mark.integration
@pytest.mark.parametrize(
    "field,value", [("reviewed_at", "2026-12-14T12:00:00+00:00"), ("status", "applied")]
)
async def test_held_sources_cannot_gain_review_or_application(
    catalogue_media_context, field, value
):
    _, _, db, _, _ = catalogue_media_context
    payload, owner, _ = await prepared(catalogue_media_context)
    add_unpublished_sources(payload)["rows"]["catalogue_source_records"][-1][field] = value
    bundle = SelectiveAppendBundle.model_validate(payload)
    with pytest.raises(SelectiveAppendError, match="HELD_SOURCE_BECAME_CANONICAL"):
        await plan(db, bundle, owner)


def bundle_manufacturer_id(payload):
    from uuid import UUID

    return UUID(payload["manufacturer_id"])


async def published_media_bundle(context, *, with_brand=False, keep_source=False):
    """Use ordinary authenticated review and publication before exporting the fixture."""
    from io import BytesIO
    from uuid import UUID

    from PIL import Image
    from sqlalchemy import delete, insert
    from tests.integration.test_catalogue_logos import _activate
    from tests.integration.test_catalogue_media import _approve_candidate, _submit

    from scale_model_collection.catalogue_media_review import (
        item_publication_readiness,
        publish_item,
        select_item_media,
        set_item_decision,
    )
    from scale_model_collection.catalogue_selective_append import (
        TABLE_ORDER,
        _reflect,
        project_row,
    )

    collector, reviewer, db, settings, storage = context
    payload, owner, unrelated = await prepared(context)
    if with_brand:
        async with db.sessions.begin() as s:
            brand = await CatalogueMutationService(s).resolve_or_create_brand(
                "Reviewed existing brand"
            )
            payload["rows"]["catalogue_items"][0]["brand_id"] = str(brand.id)
    headers = {
        "Origin": "http://testserver",
        "Content-Type": "application/json",
        settings.csrf_header_name: collector.cookies[settings.csrf_cookie_name],
    }
    reviewer_headers = {
        "Origin": "http://testserver",
        "Content-Type": "application/json",
        settings.csrf_header_name: reviewer.cookies[settings.csrf_cookie_name],
    }
    async with db.sessions.begin() as s:
        metadata = await _reflect(s, list(TABLE_ORDER))
        for name in TABLE_ORDER:
            for row in payload["rows"].get(name, []):
                await s.execute(
                    insert(metadata.tables[name]).values(**project_row(metadata.tables[name], row))
                )
    image = BytesIO()
    Image.new("RGB", (1536, 1024), "#F3EAD8").save(image, format="JPEG")
    item_id = UUID(next(iter(payload["sku_to_item_id"].values())))
    media = await _submit(
        collector,
        db,
        settings,
        storage,
        headers,
        item_id,
        image.getvalue(),
        rights={
            "rights_basis": "generated",
            "rights_confirmed": True,
            "evidence_note": "Synthetic owned illustration fixture",
        },
        content_kind="prototype_illustration",
        prototype_granularity="base_vehicle",
    )
    await _approve_candidate(reviewer, reviewer_headers, media)
    async with db.sessions.begin() as s:
        selection = await select_item_media(
            s, item_id=item_id, media_id=UUID(media["id"]), selected_by_user_id=owner
        )
        item = await s.get(CatalogueItem, item_id)
        await set_item_decision(
            s,
            item_id=item_id,
            expected_fingerprint=selection.selection_fingerprint,
            expected_item_lock_version=item.lock_version,
            decision="suitable",
            comment="Reviewed exact synthetic native",
            reviewer_user_id=owner,
            decision_source="owner",
        )
        readiness = await item_publication_readiness(s, item_id)
        assert readiness.ready, readiness.blockers
        await publish_item(
            s,
            item_id=item_id,
            expected_readiness_fingerprint=readiness.publication_fingerprint,
            publisher_user_id=owner,
        )
    await _activate(collector, headers, storage, bundle_manufacturer_id(payload), image.getvalue())
    from scale_model_collection.catalogue_selective_append_export import export_avd_bundle
    from scale_model_collection.models import CatalogueLogo, CatalogueMedia

    async with db.sessions() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        exact_media = await s.get(CatalogueMedia, UUID(media["id"]))
        exact_logo = await s.scalar(
            select(CatalogueLogo).where(
                CatalogueLogo.target_key == payload["manufacturer_id"],
                CatalogueLogo.status == "active",
            )
        )
        bundle, assets = await export_avd_bundle(
            s,
            manufacturer_id=bundle_manufacturer_id(payload),
            sku_to_item_id={"1001KIT": item_id},
            unpublished_source_skus=set(),
            root_review_sha256="a" * 64,
            expected_media_sha256_by_item={item_id: exact_media.content_sha256.hex()},
            expected_logo_sha256=exact_logo.content_sha256.hex(),
            storage=storage,
            target_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
        )
    if keep_source:
        return bundle, owner, unrelated, assets
    # Remove only this new source fixture to simulate a separate populated target.
    async with db.sessions.begin() as s:
        metadata = await _reflect(s, [*TABLE_ORDER, "catalogue_logo_operations"])
        await s.execute(delete(metadata.tables["catalogue_logo_operations"]))
        for name in reversed(TABLE_ORDER):
            ids = [UUID(r["id"]) for r in bundle.rows.get(name, [])]
            if ids:
                await s.execute(
                    delete(metadata.tables[name]).where(metadata.tables[name].c.id.in_(ids))
                )
    return bundle, owner, unrelated, assets


@pytest.mark.integration
@pytest.mark.parametrize(
    "mutation", [None, "stale_rights", "stale_selection", "stale_publication", "missing_objects"]
)
async def test_exact_published_media_recomputed_after_append(catalogue_media_context, mutation):
    from scale_model_collection.catalogue_media_review import public_rows_from_cohort_publications
    from scale_model_collection.catalogue_selective_append import (
        AppendObjectReceipt,
        bundle_sha256,
        object_manifest_sha256,
    )

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, unrelated, _ = await published_media_bundle(catalogue_media_context)
    if mutation:
        payload = bundle.model_dump(mode="json")
        if mutation == "stale_rights":
            payload["rows"]["catalogue_media"][0]["evidence_note"] = (
                "Unreviewed replacement declaration"
            )
        elif mutation == "stale_selection":
            payload["rows"]["catalogue_item_media_decisions"][0]["selection_fingerprint"] = {
                "hex": "0" * 64
            }
        elif mutation == "stale_publication":
            payload["rows"]["catalogue_items"][0]["prototype_model"] = "Unreviewed geometry change"
        bundle = SelectiveAppendBundle.model_validate(payload)
    before = await protected(db, unrelated)
    if mutation:
        with pytest.raises(SelectiveAppendError):
            proposed = await plan(db, bundle, owner)
            async with db.sessions.begin() as s:
                await apply_append(
                    s,
                    bundle,
                    owner_id=owner,
                    expected_plan_sha256=proposed.plan_sha256,
                    object_receipt=None
                    if mutation == "missing_objects"
                    else AppendObjectReceipt(bundle_sha256(bundle), object_manifest_sha256(bundle)),
                )
    else:
        proposed = await plan(db, bundle, owner)
        async with db.sessions.begin() as s:
            await apply_append(
                s,
                bundle,
                owner_id=owner,
                expected_plan_sha256=proposed.plan_sha256,
                object_receipt=AppendObjectReceipt(
                    bundle_sha256(bundle), object_manifest_sha256(bundle)
                ),
            )
        async with db.sessions() as s:
            public = await public_rows_from_cohort_publications(
                s, list(bundle.sku_to_item_id.values()), derivative_kind="detail"
            )
            assert set(public) == set(bundle.sku_to_item_id.values())
    assert await protected(db, unrelated) == before


@pytest.mark.integration
async def test_real_current_schema_to_0080_projection_preserves_public_media(
    catalogue_media_migration_context, tmp_path
):
    from scale_model_collection.catalogue_media_review import public_rows_from_cohort_publications
    from scale_model_collection.catalogue_selective_append import (
        apply_append_with_reserved_objects,
    )

    _, _, db, settings, _ = catalogue_media_migration_context
    database_url = settings.database_url.get_secret_value()
    bundle, owner, unrelated, assets = await published_media_bundle(
        catalogue_media_migration_context
    )
    payload = bundle.model_dump(mode="json")
    payload["target_revision"] = "20261117_0080"
    bundle = SelectiveAppendBundle.model_validate(payload)
    await db.dispose()
    try:
        downgraded = await _alembic(database_url, "downgrade", "20261117_0080")
        assert downgraded.returncode == 0, downgraded.stderr
        before = await protected(db, unrelated)
        proposed = await plan(db, bundle, owner)
        async with db.sessions.begin() as s:
            from tests.integration.test_private_media import MemoryStorage

            storage = MemoryStorage()
            await apply_append_with_reserved_objects(
                s,
                bundle,
                owner_id=owner,
                expected_plan_sha256=proposed.plan_sha256,
                storage=storage,
                assets=assets,
                journal_path=tmp_path / "schema0080.jsonl",
                target_identity={
                    "environment": "test",
                    "database": (await s.execute(text("SELECT current_database()"))).scalar_one(),
                    "bucket": "schema0080",
                },
            )
        async with db.sessions() as s:
            public = await public_rows_from_cohort_publications(
                s, list(bundle.sku_to_item_id.values()), derivative_kind="detail"
            )
            assert set(public) == set(bundle.sku_to_item_id.values())
            columns = (
                (
                    await s.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns WHERE table_name='catalogue_manufacturers'"
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert "navigation_label_ru" not in columns
            logo = (await s.execute(text("SELECT status, target_key FROM catalogue_logos"))).one()
            assert logo.status == "active" and logo.target_key == str(bundle.manufacturer_id)
            assert (
                await s.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns WHERE table_name='catalogue_logos' AND column_name='locale_scope'"
                    )
                )
                == 0
            )
        assert await protected(db, unrelated) == before
    finally:
        await db.dispose()
        restored = await _alembic(database_url, "upgrade", "head")
        assert restored.returncode == 0, restored.stderr


@pytest.mark.integration
async def test_reservation_precedes_objects_and_competing_media_uuid_cannot_write(
    catalogue_media_context, tmp_path
):
    from sqlalchemy import insert
    from sqlalchemy.exc import OperationalError
    from tests.integration.test_private_media import MemoryStorage

    from scale_model_collection.catalogue_selective_append import (
        _reflect,
        apply_append_with_reserved_objects,
        project_row,
    )

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, unrelated, assets = await published_media_bundle(catalogue_media_context)
    proposed = await plan(db, bundle, owner)
    before = await protected(db, unrelated)

    class ReservedStorage(MemoryStorage):
        checked = False

        async def put(self, *, key, body, content_type):
            if not self.checked:
                self.checked = True
                async with db.sessions() as observer:
                    assert (
                        await observer.scalar(
                            select(func.count())
                            .select_from(CatalogueManufacturer)
                            .where(CatalogueManufacturer.id == bundle.manufacturer_id)
                        )
                        == 0
                    )
                with pytest.raises(OperationalError):
                    async with db.sessions.begin() as competing:
                        await competing.execute(text("SET LOCAL lock_timeout='100ms'"))
                        metadata = await _reflect(competing, ["catalogue_media"])
                        row = bundle.rows["catalogue_media"][0]
                        await competing.execute(
                            insert(metadata.tables["catalogue_media"]).values(
                                **project_row(metadata.tables["catalogue_media"], row)
                            )
                        )
            await super().put(key=key, body=body, content_type=content_type)

    storage = ReservedStorage()
    journal = tmp_path / "reservation.jsonl"
    async with db.sessions.begin() as s:
        await apply_append_with_reserved_objects(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=proposed.plan_sha256,
            storage=storage,
            assets=assets,
            journal_path=journal,
            target_identity={
                "environment": "test",
                "database": "smc_avd_selective_append_test",
                "bucket": "test-reservation",
            },
        )
    assert storage.checked and len(storage.objects) == len(bundle.objects)
    assert await protected(db, unrelated) == before
    replay = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await apply_append_with_reserved_objects(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=replay.plan_sha256,
            storage=storage,
            assets=assets,
            journal_path=journal,
            target_identity={
                "environment": "test",
                "database": "smc_avd_selective_append_test",
                "bucket": "test-reservation",
            },
        )


@pytest.mark.integration
async def test_reserved_existing_equal_object_aborts_without_adoption(
    catalogue_media_context, tmp_path
):
    from tests.integration.test_private_media import MemoryStorage

    from scale_model_collection.catalogue_selective_append import apply_append_with_reserved_objects

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, _, assets = await published_media_bundle(catalogue_media_context)
    proposed = await plan(db, bundle, owner)
    storage = MemoryStorage()
    obj = bundle.objects[-1]
    storage.objects[obj.key] = assets[obj.asset_path]
    before = dict(storage.objects)
    journal = tmp_path / "no-write.jsonl"
    with pytest.raises(SelectiveAppendError, match="OBJECT_ALREADY_EXISTS"):
        async with db.sessions.begin() as s:
            await apply_append_with_reserved_objects(
                s,
                bundle,
                owner_id=owner,
                expected_plan_sha256=proposed.plan_sha256,
                storage=storage,
                assets=assets,
                journal_path=journal,
                target_identity={
                    "environment": "test",
                    "database": "smc_avd_selective_append_test",
                    "bucket": "test-reservation",
                },
            )
    assert storage.objects == before and not journal.exists()
    async with db.sessions() as s:
        assert await s.get(CatalogueItem, next(iter(bundle.sku_to_item_id.values()))) is None


@pytest.mark.integration
async def test_late_database_failure_retains_owned_orphan_journal_for_manual_review(
    catalogue_media_context, tmp_path
):
    import json
    import stat

    from tests.integration.test_private_media import MemoryStorage

    from scale_model_collection.catalogue_selective_append import (
        apply_append_with_reserved_objects,
        inspect_orphan_journal,
    )

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, unrelated, assets = await published_media_bundle(catalogue_media_context)
    before = await protected(db, unrelated)
    async with db.sessions.begin() as s:
        await s.execute(
            text(
                "ALTER TABLE audit_events ADD CONSTRAINT ck_append_fixture_reject CHECK(action != 'catalogue.selective_append.applied')"
            )
        )
    proposed = await plan(db, bundle, owner)
    storage = MemoryStorage()
    journal = tmp_path / "orphan.jsonl"
    target = {
        "environment": "test",
        "database": "smc_avd_selective_append_test",
        "bucket": "test-reservation",
    }
    try:
        with pytest.raises(IntegrityError):
            async with db.sessions.begin() as s:
                await apply_append_with_reserved_objects(
                    s,
                    bundle,
                    owner_id=owner,
                    expected_plan_sha256=proposed.plan_sha256,
                    storage=storage,
                    assets=assets,
                    journal_path=journal,
                    target_identity=target,
                )
        assert len(storage.objects) == len(bundle.objects)
        assert stat.S_IMODE(journal.stat().st_mode) == 0o600
        lines = [json.loads(line) for line in journal.read_text().splitlines()]
        assert (
            lines[0]["event"] == "reserved"
            and lines[-1]["event"] == "objects_verified_database_commit_pending"
        )
        async with db.sessions() as s:
            assert await s.get(CatalogueItem, next(iter(bundle.sku_to_item_id.values()))) is None
            recovery = await inspect_orphan_journal(
                s, bundle, journal_path=journal, storage=storage, expected_target_identity=target
            )
        assert set(recovery["eligible_for_explicit_manual_removal"]) == set(storage.objects)
        assert not recovery["automatic_removal_or_adoption_performed"]
        # Equal orphan bytes are still not silently adopted by a retry.
        with pytest.raises(SelectiveAppendError, match="OBJECT_ALREADY_EXISTS"):
            async with db.sessions.begin() as s:
                await apply_append_with_reserved_objects(
                    s,
                    bundle,
                    owner_id=owner,
                    expected_plan_sha256=proposed.plan_sha256,
                    storage=storage,
                    assets=assets,
                    journal_path=tmp_path / "retry.jsonl",
                    target_identity=target,
                )
        assert await protected(db, unrelated) == before
    finally:
        async with db.sessions.begin() as s:
            await s.execute(
                text("ALTER TABLE audit_events DROP CONSTRAINT ck_append_fixture_reject")
            )


@pytest.mark.integration
async def test_export_requires_one_read_only_repeatable_snapshot(catalogue_media_context):
    from tests.integration.test_private_media import MemoryStorage

    from scale_model_collection.catalogue_selective_append_export import export_avd_bundle

    _, _, db, _, _ = catalogue_media_context
    payload, _, _ = await prepared(catalogue_media_context)
    kwargs = dict(
        manufacturer_id=bundle_manufacturer_id(payload),
        sku_to_item_id={},
        unpublished_source_skus=set(),
        root_review_sha256="a" * 64,
        expected_media_sha256_by_item={},
        expected_logo_sha256="b" * 64,
        storage=MemoryStorage(),
    )
    async with db.sessions() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="CONSISTENT_SNAPSHOT"):
            await export_avd_bundle(s, **kwargs)
    async with db.sessions() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ WRITE"))
        with pytest.raises(SelectiveAppendError, match="READ_ONLY_TRANSACTION"):
            await export_avd_bundle(s, **kwargs)


@pytest.mark.integration
async def test_live_worker_heartbeat_does_not_invalidate_canonical_private_plan(
    catalogue_media_context, tmp_path
):
    from tests.integration.test_private_media import MemoryStorage

    from scale_model_collection.catalogue_selective_append import apply_append_with_reserved_objects
    from scale_model_collection.jobs import register_worker, update_worker_state
    from scale_model_collection.models import WorkerState

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, unrelated, assets = await published_media_bundle(catalogue_media_context)
    worker = "append-operational-heartbeat-" + str(uuid4())
    async with db.sessions.begin() as s:
        await register_worker(s, worker_id=worker)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        assert await update_worker_state(s, worker_id=worker, state=WorkerState.RUNNING)
    refreshed = await plan(db, bundle, owner)
    assert proposed.plan_sha256 == refreshed.plan_sha256
    before = await protected(db, unrelated)

    class HeartbeatStorage(MemoryStorage):
        async def put(self, *, key, body, content_type):
            async with db.sessions.begin() as heartbeat:
                assert await update_worker_state(
                    heartbeat, worker_id=worker, state=WorkerState.RUNNING
                )
            await super().put(key=key, body=body, content_type=content_type)

    async with db.sessions.begin() as s:
        await apply_append_with_reserved_objects(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=proposed.plan_sha256,
            storage=HeartbeatStorage(),
            assets=assets,
            journal_path=tmp_path / "heartbeat.jsonl",
            target_identity={
                "environment": "test",
                "database": "smc_avd_selective_append_test",
                "bucket": "heartbeat",
            },
        )
    assert await protected(db, unrelated) == before


@pytest.mark.integration
async def test_exported_semantic_references_allow_distinct_target_history(catalogue_media_context):
    from datetime import timedelta

    from scale_model_collection.catalogue_selective_append import (
        AppendObjectReceipt,
        bundle_sha256,
        object_manifest_sha256,
    )
    from scale_model_collection.models import CatalogueBrand, CatalogueScale

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, unrelated, _ = await published_media_bundle(
        catalogue_media_context, with_brand=True
    )
    expected = {
        "catalogue_brands": {"id", "name", "normalized_name"},
        "catalogue_scales": {"id", "denominator", "display_name"},
    }
    assert {r.table for r in bundle.references} == set(expected)
    distinct_target_history = {}
    async with db.sessions.begin() as s:
        for ref in bundle.references:
            assert set(ref.values) == expected[ref.table]
            model = CatalogueBrand if ref.table == "catalogue_brands" else CatalogueScale
            row = await s.get(model, ref.values["id"])
            changed = row.created_at - timedelta(days=1)
            distinct_target_history[(ref.table, ref.values["id"])] = changed
            row.created_at = row.updated_at = changed
    before = await protected(db, unrelated)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await apply_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=proposed.plan_sha256,
            object_receipt=AppendObjectReceipt(
                bundle_sha256(bundle), object_manifest_sha256(bundle)
            ),
        )
    assert await protected(db, unrelated) == before
    async with db.sessions() as s:
        for ref in bundle.references:
            model = CatalogueBrand if ref.table == "catalogue_brands" else CatalogueScale
            row = await s.get(model, ref.values["id"])
            changed = distinct_target_history[(ref.table, ref.values["id"])]
            assert row.created_at == changed and row.updated_at == changed


@pytest.mark.integration
@pytest.mark.parametrize("change", ["semantic_identity", "timestamp_after_plan"])
async def test_semantic_reference_identity_and_current_target_history_still_strict(
    catalogue_media_context, change
):
    from datetime import timedelta

    from scale_model_collection.models import CatalogueBrand

    _, _, db, _, _ = catalogue_media_context
    bundle, owner, _, _ = await published_media_bundle(catalogue_media_context, with_brand=True)
    ref = next(r for r in bundle.references if r.table == "catalogue_brands")
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        row = await s.get(CatalogueBrand, ref.values["id"])
        if change == "semantic_identity":
            changed_name = "Different brand identity " + str(uuid4())
            row.name = changed_name
            row.normalized_name = changed_name.lower()
        else:
            row.created_at = row.updated_at = row.created_at - timedelta(days=1)
    if change == "semantic_identity":
        with pytest.raises(SelectiveAppendError, match="APPEND_REFERENCE_CHANGED"):
            await plan(db, bundle, owner)
    else:
        with pytest.raises(SelectiveAppendError, match="APPEND_PLAN_CHANGED"):
            async with db.sessions.begin() as s:
                await apply_append(
                    s, bundle, owner_id=owner, expected_plan_sha256=proposed.plan_sha256
                )
